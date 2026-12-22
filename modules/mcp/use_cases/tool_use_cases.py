from datetime import UTC, datetime

from loguru import logger

from core.config.notification import notification_settings
from core.exceptions import ForbiddenException, NotFoundException
from modules.identity.contracts import IIdentityGateway
from modules.mcp.domain.enums import McpAuditStatus, McpErrorCode
from modules.mcp.domain.interfaces import IMcpAuditRepository
from modules.mcp.dtos.tool_dtos import (
    MAX_BATCH_TASKS,
    McpAddCommentInputDTO,
    McpBatchTaskItemResultDTO,
    McpCommentResultDTO,
    McpCreateTaskInputDTO,
    McpCreateTasksBatchInputDTO,
    McpCreateTasksBatchOutputDTO,
    McpErrorDTO,
    McpGetTaskInputDTO,
    McpListMembersInputDTO,
    McpListMembersOutputDTO,
    McpListProjectsInputDTO,
    McpListProjectsOutputDTO,
    McpListWorkspacesOutputDTO,
    McpMemberItemDTO,
    McpProjectItemDTO,
    McpSearchTasksInputDTO,
    McpSearchTasksOutputDTO,
    McpTaskDetailDTO,
    McpTaskResultDTO,
    McpTaskSummaryDTO,
    McpUpdateTaskInputDTO,
    McpWorkspaceItemDTO,
)
from modules.mcp.services.guard_service import McpGuardService
from modules.members.contracts import IMemberGateway
from modules.projects.contracts import IProjectGateway
from modules.tasks.contracts import (
    ITaskCommentCreator,
    ITaskCreator,
    ITaskGetter,
    ITaskLister,
    ITaskUpdater,
)
from modules.workspaces.contracts import IWorkspaceReader


class McpToolError(Exception):
    """Structured business error raised by MCP tool use cases."""

    def __init__(
        self,
        code: McpErrorCode,
        message: str,
        field: str | None = None,
    ) -> None:
        super().__init__(message)
        self.error = McpErrorDTO(code=code, field=field, message=message)


def _build_task_url(workspace_id: str, task_id: str) -> str:
    base_url = notification_settings.app_url.rstrip("/")
    return f"{base_url}/workspaces/{workspace_id}/tasks/{task_id}"


def _parse_iso_due_date(raw: str | None) -> datetime | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        normalized = cleaned.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed
    except ValueError as exc:
        raise McpToolError(
            code=McpErrorCode.INVALID_DUE_DATE,
            field="due_date",
            message=(
                "Định dạng hạn hoàn thành không hợp lệ. Vui lòng dùng chuẩn ISO-8601 "
                "(ví dụ: 2026-12-26T17:00:00+07:00 hoặc 2026-12-26)."
            ),
        ) from exc


class McpContextUseCases:
    """Read-only context discovery tools (workspaces, projects, members) for AI Agents."""

    def __init__(
        self,
        workspace_repo: IWorkspaceReader,
        project_repo: IProjectGateway,
        member_repo: IMemberGateway,
        manage_client: IIdentityGateway,
    ) -> None:
        self.workspace_repo = workspace_repo
        self.project_repo = project_repo
        self.member_repo = member_repo
        self.manage_client = manage_client

    async def list_workspaces(self, user_id: str) -> McpListWorkspacesOutputDTO:
        memberships = await self.member_repo.list_by_user(user_id)
        if not memberships:
            return McpListWorkspacesOutputDTO(workspaces=[], total=0)

        role_by_ws = {m.workspace_id: m.role for m in memberships}
        workspaces = await self.workspace_repo.get_by_ids(list(role_by_ws.keys()))
        items = [
            McpWorkspaceItemDTO(
                id=ws.id,
                name=ws.name,
                role=role_by_ws[ws.id],
            )
            for ws in workspaces
            if ws.id in role_by_ws
        ]
        return McpListWorkspacesOutputDTO(workspaces=items, total=len(items))

    async def list_projects(
        self, user_id: str, payload: McpListProjectsInputDTO
    ) -> McpListProjectsOutputDTO:
        member = await self.member_repo.get_member(payload.workspace_id, user_id)
        if not member:
            raise McpToolError(
                code=McpErrorCode.FORBIDDEN_WORKSPACE,
                field="workspace_id",
                message="Bạn không có quyền truy cập Workspace này hoặc Workspace không tồn tại.",
            )

        projects = await self.project_repo.list_by_workspace(payload.workspace_id)
        items = [McpProjectItemDTO(id=p.id, name=p.name) for p in projects]
        return McpListProjectsOutputDTO(
            workspace_id=payload.workspace_id,
            projects=items,
            total=len(items),
        )

    async def list_workspace_members(
        self, user_id: str, payload: McpListMembersInputDTO
    ) -> McpListMembersOutputDTO:
        caller = await self.member_repo.get_member(payload.workspace_id, user_id)
        if not caller:
            raise McpToolError(
                code=McpErrorCode.FORBIDDEN_WORKSPACE,
                field="workspace_id",
                message="Bạn không có quyền truy cập Workspace này hoặc Workspace không tồn tại.",
            )

        members = await self.member_repo.list_by_workspace(payload.workspace_id)
        user_info_map: dict[str, tuple[str, str]] = {}
        try:
            users = await self.manage_client.list_users()
            for u in users:
                user_info_map[str(u.id)] = (u.name or "", u.email or "")
        except Exception as exc:
            logger.warning(
                f"[MCP] IIdentityGateway list_users fallback triggered: {exc}"
            )

        query = payload.search.strip().lower() if payload.search else None
        items: list[McpMemberItemDTO] = []
        for m in members:
            name, email = user_info_map.get(str(m.user_id), (f"User {m.user_id}", ""))
            if query and query not in name.lower() and query not in email.lower():
                continue
            items.append(
                McpMemberItemDTO(
                    member_id=m.id,
                    user_id=str(m.user_id),
                    name=name,
                    email=email,
                    role=m.role,
                )
            )

        return McpListMembersOutputDTO(
            workspace_id=payload.workspace_id,
            members=items,
            total=len(items),
        )


class McpSearchTasksUseCase:
    """Search existing tasks in a project so AI Agents can prevent duplicate creation."""

    def __init__(
        self,
        member_repo: IMemberGateway,
        project_repo: IProjectGateway,
        list_tasks_uc: ITaskLister,
    ) -> None:
        self.member_repo = member_repo
        self.project_repo = project_repo
        self.list_tasks_uc = list_tasks_uc

    async def execute(
        self, user_id: str, payload: McpSearchTasksInputDTO
    ) -> McpSearchTasksOutputDTO:
        caller = await self.member_repo.get_member(payload.workspace_id, user_id)
        if not caller:
            raise McpToolError(
                code=McpErrorCode.FORBIDDEN_WORKSPACE,
                field="workspace_id",
                message="Bạn không có quyền truy cập Workspace này hoặc Workspace không tồn tại.",
            )

        project = await self.project_repo.get_by_id(payload.project_id)
        if not project or project.workspace_id != payload.workspace_id:
            raise McpToolError(
                code=McpErrorCode.PROJECT_NOT_FOUND,
                field="project_id",
                message="Không tìm thấy Project trong Workspace đã chỉ định.",
            )

        listed = await self.list_tasks_uc.execute(
            workspace_id=payload.workspace_id,
            user_id=user_id,
            project_id=payload.project_id,
            assignee_id=payload.assignee_id,
            status=payload.status,
            search=payload.search,
        )

        filtered = listed.documents
        if payload.priority is not None:
            filtered = [t for t in filtered if t.priority == payload.priority]

        sliced = filtered[: payload.limit]
        items = [
            McpTaskSummaryDTO(
                id=t.id,
                name=t.name,
                status=t.status,
                priority=t.priority,
                assignee_ids=list(t.assignee_ids or []),
                assignee_names=[a.name for a in (t.assignees or [])],
                due_date=t.due_date,
                url=_build_task_url(t.workspace_id, t.id),
            )
            for t in sliced
        ]
        return McpSearchTasksOutputDTO(
            workspace_id=payload.workspace_id,
            project_id=payload.project_id,
            tasks=items,
            total=len(items),
        )


class McpCreateTaskUseCase:
    """Create a single task via MCP with real-time RBAC, idempotency, notifications, and audit log."""

    def __init__(
        self,
        member_repo: IMemberGateway,
        project_repo: IProjectGateway,
        create_task_uc: ITaskCreator,
        audit_repo: IMcpAuditRepository,
        guard_service: McpGuardService,
    ) -> None:
        self.member_repo = member_repo
        self.project_repo = project_repo
        self.create_task_uc = create_task_uc
        self.audit_repo = audit_repo
        self.guard_service = guard_service

    async def _record_audit(
        self,
        user_id: str,
        token_id: str | None,
        tool_name: str,
        status: McpAuditStatus,
        workspace_id: str | None = None,
        project_id: str | None = None,
        task_id: str | None = None,
        error_code: str | None = None,
    ) -> None:
        try:
            await self.audit_repo.create(
                user_id=user_id,
                token_id=token_id,
                tool_name=tool_name,
                status=status,
                workspace_id=workspace_id,
                project_id=project_id,
                task_id=task_id,
                error_code=error_code,
            )
        except Exception as exc:
            logger.warning(f"[MCP] Failed to write audit log entry: {exc}")

    async def execute(
        self,
        user_id: str,
        token_id: str | None,
        payload: McpCreateTaskInputDTO,
        tool_name: str = "create_task",
    ) -> McpTaskResultDTO:
        if payload.idempotency_key:
            cached = await self.guard_service.get_idempotent_result(
                user_id=user_id,
                idempotency_key=f"{tool_name}:{payload.idempotency_key}",
            )
            if cached is not None:
                return McpTaskResultDTO.model_validate(cached)

        try:
            caller = await self.member_repo.get_member(payload.workspace_id, user_id)
            if not caller:
                raise McpToolError(
                    code=McpErrorCode.FORBIDDEN_WORKSPACE,
                    field="workspace_id",
                    message="Bạn không có quyền truy cập Workspace này hoặc Workspace không tồn tại.",
                )

            project = await self.project_repo.get_by_id(payload.project_id)
            if not project or project.workspace_id != payload.workspace_id:
                raise McpToolError(
                    code=McpErrorCode.PROJECT_NOT_FOUND,
                    field="project_id",
                    message="Không tìm thấy Project thuộc Workspace đã chọn.",
                )

            parsed_due_date = _parse_iso_due_date(payload.due_date)

            for a_id in payload.assignee_ids:
                a_member = await self.member_repo.get_by_id(a_id)
                if not a_member or a_member.workspace_id != payload.workspace_id:
                    raise McpToolError(
                        code=McpErrorCode.INVALID_ASSIGNEE,
                        field="assignee_ids",
                        message=(
                            f"Thành viên '{a_id}' không thuộc Workspace này. "
                            "Hãy gọi list_workspace_members để lấy member_id hợp lệ."
                        ),
                    )

            created = await self.create_task_uc.execute(
                name=payload.name,
                status=payload.status,
                workspace_id=payload.workspace_id,
                project_id=payload.project_id,
                user_id=user_id,
                priority=payload.priority,
                labels=payload.labels,
                due_date=parsed_due_date,
                assignee_ids=payload.assignee_ids,
                description=payload.description,
            )

            result = McpTaskResultDTO(
                id=created.id,
                name=created.name,
                status=created.status,
                priority=created.priority,
                labels=list(created.labels or []),
                workspace_id=created.workspace_id,
                project_id=created.project_id,
                assignee_ids=list(created.assignee_ids or []),
                due_date=created.due_date,
                url=_build_task_url(created.workspace_id, created.id),
                created_at=created.created_at,
            )

            await self._record_audit(
                user_id=user_id,
                token_id=token_id,
                tool_name=tool_name,
                status=McpAuditStatus.SUCCESS,
                workspace_id=created.workspace_id,
                project_id=created.project_id,
                task_id=created.id,
            )

            if payload.idempotency_key:
                await self.guard_service.store_idempotent_result(
                    user_id=user_id,
                    idempotency_key=f"{tool_name}:{payload.idempotency_key}",
                    payload=result.model_dump(mode="json"),
                )

            return result

        except McpToolError as exc:
            await self._record_audit(
                user_id=user_id,
                token_id=token_id,
                tool_name=tool_name,
                status=McpAuditStatus.FAILED,
                workspace_id=payload.workspace_id,
                project_id=payload.project_id,
                error_code=exc.error.code.value,
            )
            raise
        except ForbiddenException as exc:
            err = McpToolError(
                code=McpErrorCode.FORBIDDEN_WORKSPACE,
                field="workspace_id",
                message=str(exc),
            )
            await self._record_audit(
                user_id=user_id,
                token_id=token_id,
                tool_name=tool_name,
                status=McpAuditStatus.FAILED,
                workspace_id=payload.workspace_id,
                project_id=payload.project_id,
                error_code=err.error.code.value,
            )
            raise err from exc


class McpCreateTasksBatchUseCase:
    """Create 1..20 tasks in a single MCP request with independent per-item partial success."""

    def __init__(
        self,
        member_repo: IMemberGateway,
        create_task_mcp_uc: McpCreateTaskUseCase,
        guard_service: McpGuardService,
    ) -> None:
        self.member_repo = member_repo
        self.create_task_mcp_uc = create_task_mcp_uc
        self.guard_service = guard_service

    async def execute(
        self,
        user_id: str,
        token_id: str | None,
        payload: McpCreateTasksBatchInputDTO,
    ) -> McpCreateTasksBatchOutputDTO:
        if not payload.tasks:
            raise McpToolError(
                code=McpErrorCode.VALIDATION_ERROR,
                field="tasks",
                message="Danh sách tasks không được rỗng (cần từ 1 đến 20 task).",
            )

        if len(payload.tasks) > MAX_BATCH_TASKS:
            raise McpToolError(
                code=McpErrorCode.BATCH_LIMIT_EXCEEDED,
                field="tasks",
                message=(
                    f"Vượt quá giới hạn tạo hàng loạt: tối đa {MAX_BATCH_TASKS} task "
                    f"mỗi lần gọi (đã gửi {len(payload.tasks)})."
                ),
            )

        if payload.idempotency_key:
            cached = await self.guard_service.get_idempotent_result(
                user_id=user_id,
                idempotency_key=f"create_tasks_batch:{payload.idempotency_key}",
            )
            if cached is not None:
                return McpCreateTasksBatchOutputDTO.model_validate(cached)

        caller = await self.member_repo.get_member(payload.workspace_id, user_id)
        if not caller:
            raise McpToolError(
                code=McpErrorCode.FORBIDDEN_WORKSPACE,
                field="workspace_id",
                message="Bạn không có quyền truy cập Workspace này hoặc Workspace không tồn tại.",
            )

        results: list[McpBatchTaskItemResultDTO] = []
        succeeded = 0
        failed = 0

        for idx, item in enumerate(payload.tasks):
            try:
                single_input = McpCreateTaskInputDTO(
                    workspace_id=payload.workspace_id,
                    project_id=item.project_id or payload.project_id,
                    name=item.name,
                    description=item.description,
                    status=item.status,
                    priority=item.priority,
                    labels=item.labels,
                    due_date=item.due_date,
                    assignee_ids=item.assignee_ids,
                )
                created = await self.create_task_mcp_uc.execute(
                    user_id=user_id,
                    token_id=token_id,
                    payload=single_input,
                    tool_name="create_tasks_batch",
                )
                results.append(
                    McpBatchTaskItemResultDTO(
                        index=idx,
                        success=True,
                        task=created,
                        error=None,
                    )
                )
                succeeded += 1
            except McpToolError as exc:
                results.append(
                    McpBatchTaskItemResultDTO(
                        index=idx,
                        success=False,
                        task=None,
                        error=exc.error,
                    )
                )
                failed += 1
            except Exception as exc:
                results.append(
                    McpBatchTaskItemResultDTO(
                        index=idx,
                        success=False,
                        task=None,
                        error=McpErrorDTO(
                            code=McpErrorCode.VALIDATION_ERROR,
                            field=None,
                            message=str(exc),
                        ),
                    )
                )
                failed += 1

        output = McpCreateTasksBatchOutputDTO(
            total_requested=len(payload.tasks),
            succeeded_count=succeeded,
            failed_count=failed,
            results=results,
        )

        if payload.idempotency_key:
            await self.guard_service.store_idempotent_result(
                user_id=user_id,
                idempotency_key=f"create_tasks_batch:{payload.idempotency_key}",
                payload=output.model_dump(mode="json"),
            )

        return output


class McpGetTaskUseCase:
    """Fetch full details of a single Meetly task with RBAC enforcement."""

    def __init__(self, get_task_uc: ITaskGetter) -> None:
        self.get_task_uc = get_task_uc

    async def execute(
        self, user_id: str, payload: McpGetTaskInputDTO
    ) -> McpTaskDetailDTO:
        try:
            task = await self.get_task_uc.execute(
                task_id=payload.task_id,
                user_id=user_id,
            )
        except NotFoundException as exc:
            raise McpToolError(
                code=McpErrorCode.TASK_NOT_FOUND,
                field="task_id",
                message="Không tìm thấy công việc với task_id đã cung cấp.",
            ) from exc
        except ForbiddenException as exc:
            raise McpToolError(
                code=McpErrorCode.FORBIDDEN_WORKSPACE,
                field="task_id",
                message="Bạn không có quyền xem công việc này.",
            ) from exc

        return McpTaskDetailDTO(
            id=task.id,
            identifier=task.identifier,
            name=task.name,
            description=task.description,
            status=task.status,
            priority=task.priority,
            labels=list(task.labels or []),
            workspace_id=task.workspace_id,
            project_id=task.project_id,
            project_name=task.project.name if task.project else None,
            assignee_ids=list(task.assignee_ids or []),
            assignee_names=[a.name for a in (task.assignees or [])],
            start_date=task.start_date,
            due_date=task.due_date,
            archived_at=task.archived_at,
            url=_build_task_url(task.workspace_id, task.id),
            created_at=task.created_at,
            updated_at=task.updated_at,
        )


class McpUpdateTaskUseCase:
    """Update an existing task via MCP with activity logging, notifications, and audit log."""

    def __init__(
        self,
        update_task_uc: ITaskUpdater,
        audit_repo: IMcpAuditRepository,
    ) -> None:
        self.update_task_uc = update_task_uc
        self.audit_repo = audit_repo

    async def execute(
        self,
        user_id: str,
        token_id: str | None,
        payload: McpUpdateTaskInputDTO,
    ) -> McpTaskResultDTO:
        parsed_due_date = _parse_iso_due_date(payload.due_date)
        try:
            updated = await self.update_task_uc.execute(
                task_id=payload.task_id,
                user_id=user_id,
                name=payload.name,
                status=payload.status,
                priority=payload.priority,
                labels=payload.labels,
                assignee_ids=payload.assignee_ids,
                due_date=parsed_due_date,
                clear_due_date=payload.clear_due_date,
                archived=payload.archived,
                description=payload.description,
            )
        except NotFoundException as exc:
            await self._record_audit(
                user_id=user_id,
                token_id=token_id,
                status=McpAuditStatus.FAILED,
                task_id=payload.task_id,
                error_code=McpErrorCode.TASK_NOT_FOUND.value,
            )
            raise McpToolError(
                code=McpErrorCode.TASK_NOT_FOUND,
                field="task_id",
                message="Không tìm thấy công việc cần cập nhật.",
            ) from exc
        except ForbiddenException as exc:
            await self._record_audit(
                user_id=user_id,
                token_id=token_id,
                status=McpAuditStatus.FAILED,
                task_id=payload.task_id,
                error_code=McpErrorCode.FORBIDDEN_WORKSPACE.value,
            )
            raise McpToolError(
                code=McpErrorCode.FORBIDDEN_WORKSPACE,
                field="task_id",
                message=str(exc),
            ) from exc

        await self._record_audit(
            user_id=user_id,
            token_id=token_id,
            status=McpAuditStatus.SUCCESS,
            workspace_id=updated.workspace_id,
            project_id=updated.project_id,
            task_id=updated.id,
        )

        return McpTaskResultDTO(
            id=updated.id,
            name=updated.name,
            status=updated.status,
            priority=updated.priority,
            labels=list(updated.labels or []),
            workspace_id=updated.workspace_id,
            project_id=updated.project_id,
            assignee_ids=list(updated.assignee_ids or []),
            due_date=updated.due_date,
            url=_build_task_url(updated.workspace_id, updated.id),
            created_at=updated.created_at,
        )

    async def _record_audit(
        self,
        user_id: str,
        token_id: str | None,
        status: McpAuditStatus,
        workspace_id: str | None = None,
        project_id: str | None = None,
        task_id: str | None = None,
        error_code: str | None = None,
    ) -> None:
        try:
            await self.audit_repo.create(
                user_id=user_id,
                token_id=token_id,
                tool_name="update_task",
                status=status,
                workspace_id=workspace_id,
                project_id=project_id,
                task_id=task_id,
                error_code=error_code,
            )
        except Exception as exc:
            logger.warning(f"[MCP] Failed to write update_task audit log: {exc}")


class McpAddCommentUseCase:
    """Add a comment to a task via MCP with notifications and audit log."""

    def __init__(
        self,
        create_comment_uc: ITaskCommentCreator,
        get_task_uc: ITaskGetter,
        audit_repo: IMcpAuditRepository,
    ) -> None:
        self.create_comment_uc = create_comment_uc
        self.get_task_uc = get_task_uc
        self.audit_repo = audit_repo

    async def execute(
        self,
        user_id: str,
        token_id: str | None,
        payload: McpAddCommentInputDTO,
    ) -> McpCommentResultDTO:
        try:
            task = await self.get_task_uc.execute(
                task_id=payload.task_id,
                user_id=user_id,
            )
            comment = await self.create_comment_uc.execute(
                task_id=payload.task_id,
                user_id=user_id,
                content=payload.content,
                mentions=payload.mentions,
            )
        except NotFoundException as exc:
            raise McpToolError(
                code=McpErrorCode.TASK_NOT_FOUND,
                field="task_id",
                message="Không tìm thấy công việc để bình luận.",
            ) from exc
        except ForbiddenException as exc:
            raise McpToolError(
                code=McpErrorCode.FORBIDDEN_WORKSPACE,
                field="task_id",
                message="Bạn không có quyền bình luận trên công việc này.",
            ) from exc

        try:
            await self.audit_repo.create(
                user_id=user_id,
                token_id=token_id,
                tool_name="add_comment",
                status=McpAuditStatus.SUCCESS,
                workspace_id=task.workspace_id,
                project_id=task.project_id,
                task_id=task.id,
            )
        except Exception as exc:
            logger.warning(f"[MCP] Failed to write add_comment audit log: {exc}")

        return McpCommentResultDTO(
            id=comment.id,
            task_id=comment.task_id,
            user_id=comment.user_id,
            author_name=comment.user.name if comment.user else user_id,
            content=comment.content,
            created_at=comment.created_at,
            task_url=_build_task_url(task.workspace_id, task.id),
        )
