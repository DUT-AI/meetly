from mcp.server.mcpserver import MCPServer


def register_workflow_prompts(server: MCPServer) -> None:
    """Register reusable Meetly workflow prompts for AI Agents."""

    @server.prompt(
        name="create_tasks_from_meeting",
        title="Tạo công việc từ biên bản họp",
        description=(
            "Quy trình chuẩn trích xuất action items từ biên bản/ghi chú cuộc họp, "
            "đối chiếu thành viên, kiểm tra trùng lặp và tạo hàng loạt trên Meetly."
        ),
    )
    def create_tasks_from_meeting(
        meeting_notes: str,
        project_hint: str = "",
    ) -> str:
        project_line = (
            f"Dự án mục tiêu gợi ý: {project_hint}\n" if project_hint.strip() else ""
        )
        return (
            "Hãy chuyển biên bản cuộc họp sau thành danh sách công việc trên Meetly theo đúng quy trình:\n"
            "1. Gọi `list_workspaces` và `list_projects` để xác định chính xác `workspace_id` và `project_id`.\n"
            "2. Gọi `list_workspace_members` để ánh xạ tên người phụ trách trong biên bản sang đúng `member_id`.\n"
            "3. Gọi `search_tasks` trên project đó để kiểm tra các task đã tồn tại nhằm tránh tạo trùng.\n"
            "4. Trích xuất từng action item gồm: tiêu đề ngắn gọn, mô tả ngữ cảnh, người thực hiện (`member_id`), "
            "độ ưu tiên (`LOW`/`MEDIUM`/`HIGH`/`URGENT`) và hạn chót định dạng ISO-8601 `+07:00` (chỉ điền nếu biên bản có nêu).\n"
            "5. Trình bày bảng tóm tắt các task dự kiến để người dùng xác nhận trước; "
            "sau khi người dùng đồng ý, gọi `create_tasks_batch` kèm `idempotency_key` ổn định và trả về danh sách link `url`.\n\n"
            f"{project_line}"
            f"Biên bản cuộc họp:\n{meeting_notes}"
        )

    @server.prompt(
        name="project_status_report",
        title="Báo cáo tiến độ Project",
        description=(
            "Tổng hợp nhanh trạng thái công việc (đang làm, chờ duyệt, tồn đọng, quá hạn) "
            "của một Project trên Meetly."
        ),
    )
    def project_status_report(project_name: str = "") -> str:
        target = (
            f" cho dự án '{project_name}'"
            if project_name.strip()
            else " cho dự án người dùng chọn"
        )
        return (
            f"Hãy lập báo cáo tiến độ công việc{target} trên Meetly:\n"
            "1. Gọi `list_workspaces` và `list_projects` để tìm đúng `workspace_id` và `project_id`.\n"
            "2. Gọi `search_tasks` (limit=50) để lấy danh sách task hiện tại của dự án.\n"
            "3. Phân nhóm rõ theo trạng thái (`IN_PROGRESS`, `IN_REVIEW`, `TODO`, `BACKLOG`, `DONE`), "
            "làm nổi bật các task độ ưu tiên `URGENT`/`HIGH` hoặc đã/sắp quá hạn (`due_date`).\n"
            "4. Trình bày ngắn gọn, nêu rõ người phụ trách và gắn link `url` cho các task cần chú ý."
        )
