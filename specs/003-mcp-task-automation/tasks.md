---

description: "Actionable, dependency-ordered task list for Meetly Remote MCP Server (003-mcp-task-automation)"
---

# Tasks: MCP Server cho Tự động hóa Tạo Task qua AI Agent

**Input**: Design documents from `/specs/003-mcp-task-automation/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/mcp-tools.md`, `contracts/token-management-api.yaml`, `quickstart.md`

**Tests**: Bắt buộc theo Nguyên tắc V của Meetly Constitution (mọi endpoint, use case và luồng MCP phải có kiểm thử tự động `pytest` + kiểm tra kiểu TypeScript `pnpm tsc --noEmit`).

**Organization**: Công việc được nhóm theo từng User Story (P1 → P2 → P3) để có thể triển khai và kiểm thử độc lập từng phần.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể chạy song song (khác file, không phụ thuộc task chưa hoàn thành)
- **[Story]**: User Story tương ứng (`[US1]`..`[US5]`), chỉ áp dụng cho các phase User Story
- Luôn ghi rõ đường dẫn file cụ thể trong mô tả

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Khởi tạo cấu trúc module `modules/mcp/` và bổ sung dependency SDK MCP chính thức

- [X] T001 Add `"mcp>=1.10.0"` dependency to `pyproject.toml` and sync lockfile with `uv lock` (updated `pyproject.toml`; run `uv lock` in Python/Docker env)
- [X] T002 Create module package skeleton (`__init__.py` files) under `modules/mcp/`, `modules/mcp/domain/`, `modules/mcp/dtos/`, `modules/mcp/models/`, `modules/mcp/repository/`, `modules/mcp/services/`, `modules/mcp/use_cases/`, and `tests/modules/mcp/`
- [X] T003 [P] Create frontend feature directory skeleton under `web/src/features/mcp/`, `web/src/features/mcp/api/`, and `web/src/features/mcp/components/`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Hạ tầng cốt lõi bắt buộc hoàn thành trước mọi User Story (database models, migration, crypto, repositories, Redis guard, Dishka DI, Remote MCP transport & Bearer auth)

**⚠️ CRITICAL**: Không bắt đầu User Story nào cho tới khi Phase 2 hoàn tất.

- [X] T004 [P] Define enums `McpTokenStatus` (`ACTIVE`, `EXPIRED`, `REVOKED`), `McpAuditStatus` (`SUCCESS`, `FAILED`), and `McpErrorCode` (`UNAUTHORIZED`, `TOKEN_REVOKED`, `TOKEN_EXPIRED`, `FORBIDDEN_WORKSPACE`, `PROJECT_NOT_FOUND`, `INVALID_ASSIGNEE`, `INVALID_DUE_DATE`, `BATCH_LIMIT_EXCEEDED`, `VALIDATION_ERROR`, `RATE_LIMITED`) in `modules/mcp/domain/enums.py`
- [X] T005 [P] Define domain entities `McpAccessToken` and `McpAuditEntry` (including computed status rule: `REVOKED` if `revoked_at IS NOT NULL`, `EXPIRED` if `expires_at IS NOT NULL and expires_at <= now(UTC)`, else `ACTIVE`) in `modules/mcp/domain/entities.py`
- [X] T006 [P] Define abstract repository interfaces `IMcpTokenRepository` and `IMcpAuditRepository` in `modules/mcp/domain/interfaces.py`
- [X] T007 [P] Create SQLAlchemy model `McpAccessTokenModel` (`mcp_access_tokens`: `id` String(36) PK ULID, `user_id` String(64) Not Null Indexed, `name` String(100) Not Null, `token_prefix` String(20) Not Null, `token_hash` String(64) Not Null Unique Indexed, `expires_at` DateTime(timezone=True) Nullable, `last_used_at` DateTime(timezone=True) Nullable, `revoked_at` DateTime(timezone=True) Nullable, `created_at`/`updated_at` DateTime(timezone=True) Not Null; indexes `ux_mcp_access_tokens_token_hash`, `ix_mcp_access_tokens_user_id_created_at`) in `modules/mcp/models/access_token.py`
- [X] T008 [P] Create SQLAlchemy model `McpAuditLogModel` (`mcp_audit_logs`: `id` String(36) PK ULID, `user_id` String(64) Not Null Indexed, `token_id` String(36) FK `mcp_access_tokens.id` ON DELETE SET NULL Nullable Indexed, `tool_name` String(64) Not Null, `workspace_id` String(36) Nullable Indexed, `project_id` String(36) Nullable Indexed, `task_id` String(36) Nullable Indexed, `status` String(16) Not Null, `error_code` String(64) Nullable, `created_at` DateTime(timezone=True) Not Null Indexed; indexes `ix_mcp_audit_logs_user_id_created_at`, `ix_mcp_audit_logs_task_id`) in `modules/mcp/models/audit_log.py`
- [X] T009 Export both models in `modules/mcp/models/__init__.py` and create reversible Alembic migration (`upgrade` + `downgrade`) for `mcp_access_tokens` and `mcp_audit_logs` in `migrations/versions/`
- [X] T010 [P] Implement token generation (`mtly_mcp_` prefix + `secrets.token_urlsafe(32)`), safe display prefix extraction (`token_prefix`), and SHA-256 hex hashing (`token_hash`) in `modules/mcp/services/token_crypto.py`
- [X] T011 [P] Implement async SQLAlchemy `McpTokenRepository` (create, get_by_hash, list_by_user, get_by_id_for_user, revoke, touch_last_used_at) in `modules/mcp/repository/token_repository.py`
- [X] T012 [P] Implement async SQLAlchemy `McpAuditRepository` (create audit log entry without failing caller on transient log error) in `modules/mcp/repository/audit_repository.py`
- [X] T013 [P] Implement Redis `McpGuardService` for idempotency cache (`mcp:idem:{user_id}:{idempotency_key}`, TTL `300s`) and sliding-window rate limiter (`mcp:ratelimit:{token_id}`, `60` tool calls / `60s`) in `modules/mcp/services/guard_service.py`
- [X] T014 [P] Define shared structured error DTO `McpErrorDTO` (`code`, `field`, `message`) and common context DTOs in `modules/mcp/dtos/tool_dtos.py`
- [X] T015 Create Dishka DI provider `McpProvider` binding repositories, guard service, and use cases in `modules/mcp/di.py` and register `McpProvider()` in `apps/api/di.py`
- [X] T016 Implement Remote MCP Streamable HTTP server (`FastMCP(..., stateless_http=True, json_response=True)`) with Bearer token authentication middleware (`Authorization: Bearer mtly_mcp_...`, verifying SHA-256 hash, rejecting `TOKEN_REVOKED`/`TOKEN_EXPIRED`/`UNAUTHORIZED` immediately, enforcing rate limit, and updating `last_used_at`) in `modules/mcp/services/mcp_server.py`
- [X] T017 Mount Remote MCP ASGI app at `/mcp` and import `modules.mcp.models` in lifespan auto-heal inside `apps/api/main.py`

**Checkpoint**: Hạ tầng DB, xác thực Bearer token, rate limit, Dishka DI và endpoint `/mcp` đã sẵn sàng — có thể triển khai các User Story.

---

## Phase 3: User Story 1 - Kết nối AI Agent và Tra cứu Ngữ cảnh Công việc (Priority: P1) 🎯 MVP

**Goal**: Cho phép AI Agent đã xác thực tra cứu chính xác danh sách Workspace, Project và Thành viên thuộc quyền truy cập của người dùng sở hữu khóa MCP.

**Independent Test**: Kết nối qua ASGI Streamable HTTP `/mcp` với khóa hợp lệ, gọi `list_workspaces`, `list_projects`, `list_workspace_members` và xác nhận chỉ trả về dữ liệu của Workspace mà người dùng tham gia; từ chối khóa sai/đã thu hồi và chặn Workspace ngoài quyền với `FORBIDDEN_WORKSPACE`.

### Tests for User Story 1

- [X] T018 [P] [US1] Write unit tests for context lookup use cases (`list_workspaces`, `list_projects`, `list_workspace_members` with optional `search` filter and `FORBIDDEN_WORKSPACE` isolation) in `tests/modules/mcp/test_mcp_tool_use_cases.py`
- [X] T019 [P] [US1] Write ASGI Streamable HTTP integration tests for `/mcp` (`tools/list`, Bearer auth rejection for missing/invalid/revoked/expired tokens, and `list_workspaces` round-trip) in `tests/modules/mcp/test_mcp_http_protocol.py`

### Implementation for User Story 1

- [X] T020 [P] [US1] Add typed input/output Pydantic DTOs for `list_workspaces`, `list_projects`, and `list_workspace_members` matching `contracts/mcp-tools.md` in `modules/mcp/dtos/tool_dtos.py`
- [X] T021 [US1] Implement `McpContextUseCases` (`list_workspaces`, `list_projects`, `list_workspace_members` using `IWorkspaceRepository`, `IProjectRepository`, `IMemberRepository`, and `ManageClient` with live membership checks and case-insensitive `search` filter) in `modules/mcp/use_cases/tool_use_cases.py`
- [X] T022 [US1] Register `list_workspaces`, `list_projects`, and `list_workspace_members` tools on the FastMCP server with clear AI-facing tool descriptions and structured `McpErrorDTO` mapping in `modules/mcp/services/mcp_server.py`
- [X] T023 [US1] Wire `McpContextUseCases` into `McpProvider` in `modules/mcp/di.py`

**Checkpoint**: User Story 1 hoàn chỉnh và kiểm thử độc lập — AI Agent có thể kết nối `/mcp` và tra cứu đúng ngữ cảnh công việc.

---

## Phase 4: User Story 2 - Tạo Task Tự động từ Hội thoại với AI Agent (Priority: P1) 🎯 MVP

**Goal**: Cho phép AI Agent tạo mới một task hợp lệ vào đúng Project thông qua `create_task`, áp dụng mặc định `TODO`/`MEDIUM`, kích hoạt thông báo tiêu chuẩn của Meetly, hỗ trợ `idempotency_key` và ghi nhật ký kiểm toán.

**Independent Test**: Gửi lời gọi `create_task` qua MCP với đủ trường và với chỉ 3 trường tối thiểu (`workspace_id`, `project_id`, `name`), xác nhận task được tạo trong DB, trả về đường dẫn trực tiếp `{app_url}/workspaces/{workspace_id}/tasks/{task_id}`, thông báo được gửi, bản ghi `mcp_audit_logs` được lưu, và các lỗi (`PROJECT_NOT_FOUND`, `INVALID_ASSIGNEE`, `INVALID_DUE_DATE`, `VALIDATION_ERROR`) trả về `McpErrorDTO` chuẩn.

### Tests for User Story 2

- [X] T024 [P] [US2] Add unit tests for `create_task` (full fields, defaults `status=TODO` & `priority=MEDIUM`, `name` 1..255 validation, invalid ISO-8601 `due_date`, cross-workspace `project_id` rejection, non-member `assignee_ids` rejection, `idempotency_key` replay, and `mcp_audit_logs` entry creation) in `tests/modules/mcp/test_mcp_tool_use_cases.py`
- [X] T025 [P] [US2] Add ASGI HTTP integration test for `create_task` tool invocation and direct task URL verification in `tests/modules/mcp/test_mcp_http_protocol.py`

### Implementation for User Story 2

- [X] T026 [P] [US2] Add `McpCreateTaskInputDTO` (`workspace_id` required, `project_id` required, `name` stripped `1..255`, `description` optional max `10000`, `status` default `TODO`, `priority` default `MEDIUM`, `labels` optional max `20`, `due_date` optional strict ISO-8601, `assignee_ids` optional, `idempotency_key` optional max `128`) and `McpTaskResultDTO` (including `url`) in `modules/mcp/dtos/tool_dtos.py`
- [X] T027 [US2] Implement `McpCreateTaskUseCase` in `modules/mcp/use_cases/tool_use_cases.py` validating real-time workspace membership, verifying `project.workspace_id == workspace_id`, validating ISO-8601 `due_date`, checking Redis idempotency cache, delegating creation & notification dispatch to `CreateTaskUseCase`, building direct URL from `notification_settings.app_url`, and recording `McpAuditEntry` (`SUCCESS`/`FAILED`)
- [X] T028 [US2] Register `create_task` tool on FastMCP server (explicitly exposing no update/delete tools per FR-015) in `modules/mcp/services/mcp_server.py` and register `McpCreateTaskUseCase` in `modules/mcp/di.py`

**Checkpoint**: MVP cốt lõi (US1 + US2) đã hoạt động trọn vẹn end-to-end từ kết nối AI Agent tới tạo task tự động kèm thông báo và kiểm toán.

---

## Phase 5: User Story 3 - Tạo Nhiều Task Hàng loạt từ Một Đoạn Hội thoại (Priority: P2)

**Goal**: Cho phép AI Agent tạo từ 1 đến 20 task trong một lời gọi `create_tasks_batch`, xử lý độc lập từng mục (partial success), gửi thông báo riêng lẻ cho từng task tạo thành công và trả về báo cáo tổng hợp theo chỉ số.

**Independent Test**: Gửi `create_tasks_batch` gồm 3 task (2 hợp lệ + 1 lỗi `due_date` hoặc `assignee_ids`), xác nhận `succeeded_count=2`, `failed_count=1`, 2 task hợp lệ đều tạo thành công kèm thông báo riêng lẻ và audit log; gửi 21 task xác nhận trả về `BATCH_LIMIT_EXCEEDED`.

### Tests for User Story 3

- [X] T029 [P] [US3] Add unit tests for `create_tasks_batch` (all-success batch, partial-failure isolation preserving valid tasks, empty list & >20 items returning `BATCH_LIMIT_EXCEEDED`, per-item `project_id` override validation, individual notifications via `CreateTaskUseCase`, and per-item audit logs) in `tests/modules/mcp/test_mcp_tool_use_cases.py`

### Implementation for User Story 3

- [X] T030 [P] [US3] Add `McpBatchTaskItemDTO`, `McpCreateTasksBatchInputDTO` (`tasks` list with `min_length=1`, `max_length=20`, default `project_id`, `workspace_id`, optional `idempotency_key`), `McpBatchTaskItemResultDTO`, and `McpCreateTasksBatchOutputDTO` (`total_requested`, `succeeded_count`, `failed_count`, `results`) in `modules/mcp/dtos/tool_dtos.py`
- [X] T031 [US3] Implement `McpCreateTasksBatchUseCase` in `modules/mcp/use_cases/tool_use_cases.py` enforcing the 20-task hard cap (`BATCH_LIMIT_EXCEEDED`), checking batch-level Redis idempotency, executing each item independently through `McpCreateTaskUseCase` (triggering individual notifications and audit entries per task), and aggregating ordered per-item results
- [X] T032 [US3] Register `create_tasks_batch` tool in `modules/mcp/services/mcp_server.py` and bind `McpCreateTasksBatchUseCase` in `modules/mcp/di.py`

**Checkpoint**: User Story 3 hoàn chỉnh — nhóm trưởng có thể giao cả kế hoạch nhiều task trong một lượt chat.

---

## Phase 6: User Story 4 - Quản lý Quyền Truy cập và Kiểm soát Kết nối AI Agent (Priority: P2)

**Goal**: Cung cấp REST API và giao diện web cho mọi thành viên Meetly tự tạo khóa MCP (preset 30/90/365 ngày hoặc không hết hạn, mặc định 90 ngày, hiển thị 1 lần duy nhất), xem danh sách trạng thái/lần dùng cuối và thu hồi tức thì.

**Independent Test**: Gọi `POST /api/v1/mcp/tokens` để tạo khóa, xác nhận `token` chỉ trả về khi tạo và không xuất hiện trong `GET /api/v1/mcp/tokens`; gọi `DELETE /api/v1/mcp/tokens/{token_id}` và xác nhận lời gọi `/mcp` dùng khóa đó bị từ chối ngay lập tức với `TOKEN_REVOKED`. Kiểm tra UI quản lý khóa biên dịch sạch bằng `pnpm tsc --noEmit`.

### Tests for User Story 4

- [X] T033 [P] [US4] Write unit tests for `CreateMcpTokenUseCase`, `ListMcpTokensUseCase`, and `RevokeMcpTokenUseCase` (preset expiration validation `30/90/365/null` default `90`, `name` 1..100, SHA-256 persistence without raw token, cross-user revoke 404 protection, instant revocation) in `tests/modules/mcp/test_token_use_cases.py`
- [X] T034 [P] [US4] Add ASGI integration test verifying full lifecycle `POST /api/v1/mcp/tokens` → successful `/mcp` call → `DELETE /api/v1/mcp/tokens/{id}` → immediate 401/revoked rejection in `tests/modules/mcp/test_mcp_http_protocol.py`

### Implementation for User Story 4 (Backend)

- [X] T035 [P] [US4] Create Pydantic DTOs `McpTokenCreateDTO` (`name` `1..100`, `expires_in_days` in `{30, 90, 365, None}` default `90`), `McpTokenResponseDTO`, `McpTokenCreatedResponseDTO` (includes `token` once + `mcp_endpoint_path`), and `McpTokenListResponseDTO` matching `contracts/token-management-api.yaml` in `modules/mcp/dtos/token_dtos.py`
- [X] T036 [US4] Implement `CreateMcpTokenUseCase`, `ListMcpTokensUseCase`, and `RevokeMcpTokenUseCase` in `modules/mcp/use_cases/token_use_cases.py` and register them in `modules/mcp/di.py`
- [X] T037 [US4] Create REST router `/api/v1/mcp/tokens` (`GET`, `POST`, `DELETE /{token_id}`) using `CurrentUser` cookie auth and Dishka `@inject` in `apps/api/routers/mcp.py`, export in `apps/api/routers/__init__.py`, and include in `apps/api/main.py`

### Implementation for User Story 4 (Frontend)

- [X] T038 [P] [US4] Define TypeScript interfaces for MCP tokens and API responses matching `contracts/token-management-api.yaml` in `web/src/features/mcp/types.ts`
- [X] T039 [P] [US4] Implement TanStack Query v5 hooks (`useGetMcpTokens`, `useCreateMcpToken`, `useRevokeMcpToken`) using `@/lib/api.ts` in `web/src/features/mcp/api/use-get-mcp-tokens.ts`, `web/src/features/mcp/api/use-create-mcp-token.ts`, and `web/src/features/mcp/api/use-revoke-mcp-token.ts`
- [X] T040 [P] [US4] Build `CreateMcpTokenModal` component (input tên khóa, chọn thời hạn 30/90/365/Không hết hạn mặc định 90 ngày, màn hình copy khóa 1 lần duy nhất kèm hướng dẫn URL `/mcp`) using TailwindCSS + Radix UI in `web/src/features/mcp/components/create-mcp-token-modal.tsx`
- [X] T041 [US4] Build `McpTokensCard` component (hiển thị endpoint `/mcp`, bảng danh sách khóa với `token_prefix`, trạng thái `ACTIVE`/`EXPIRED`/`REVOKED`, `expires_at`, `last_used_at`, nút thu hồi có xác nhận) in `web/src/features/mcp/components/mcp-tokens-card.tsx`
- [X] T042 [US4] Expose `McpTokensCard` inside user account/profile settings UI in `web/src/features/auth/` (or dashboard settings page) so any logged-in Meetly member can manage their MCP tokens directly

**Checkpoint**: User Story 4 hoàn chỉnh — người dùng tự quản lý vòng đời khóa MCP an toàn trên giao diện Meetly.

---

## Phase 7: User Story 5 - Tra cứu Task Hiện có để Tránh Tạo Trùng (Priority: P3)

**Goal**: Cho phép AI Agent tìm kiếm và lọc danh sách task đang tồn tại trong một Project (`search_tasks`) trước khi tạo task mới để phát hiện trùng lặp.

**Independent Test**: Gọi `search_tasks` với các bộ lọc `search`, `status`, `priority`, `assignee_id`, `limit` (`1..50`, default `20`) và xác nhận danh sách trả về khớp dữ liệu thực tế kèm `url` mở task và chặn truy cập Workspace/Project trái phép.

### Tests for User Story 5

- [X] T043 [P] [US5] Add unit tests for `search_tasks` (keyword search, `status` + `priority` + `assignee_id` filtering, `limit` clamping `1..50`, `PROJECT_NOT_FOUND` cross-workspace guard, and `FORBIDDEN_WORKSPACE` isolation) in `tests/modules/mcp/test_mcp_tool_use_cases.py`

### Implementation for User Story 5

- [X] T044 [P] [US5] Add `McpSearchTasksInputDTO` (`workspace_id`, `project_id`, optional `search`, `status`, `priority`, `assignee_id`, `limit` default `20` range `1..50`) and `McpSearchTasksOutputDTO` in `modules/mcp/dtos/tool_dtos.py`
- [X] T045 [US5] Implement `McpSearchTasksUseCase` delegating to `ListTasksUseCase` (with `project.workspace_id == workspace_id` validation, optional `priority` filtering, `limit` slicing, and direct `url` formatting) in `modules/mcp/use_cases/tool_use_cases.py`
- [X] T046 [US5] Register `search_tasks` tool in `modules/mcp/services/mcp_server.py` and bind `McpSearchTasksUseCase` in `modules/mcp/di.py`

**Checkpoint**: Toàn bộ 5 User Stories và 6 công cụ MCP v1 đã hoàn thiện.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Kiểm chứng tổng thể bảo mật, chất lượng mã nguồn, hợp đồng công cụ và chạy xác thực theo `quickstart.md`

- [X] T047 [P] Add protocol regression assertion in `tests/modules/mcp/test_mcp_http_protocol.py` confirming `tools/list` exposes strictly the 6 v1 tools (`list_workspaces`, `list_projects`, `list_workspace_members`, `search_tasks`, `create_task`, `create_tasks_batch`) and zero update/delete tools (FR-015)
- [X] T048 [P] Audit loguru logging statements across `modules/mcp/` and `apps/api/routers/mcp.py` to guarantee raw `mtly_mcp_...` tokens and `Authorization` headers are never logged
- [ ] T049 Run full backend quality gates (`uv run pytest tests/modules/mcp -v`, `uv run pytest`, `uv run ruff check modules/mcp apps/api/routers/mcp.py tests/modules/mcp`) and fix any issues
- [ ] T050 Run frontend quality gates (`cd web && pnpm tsc --noEmit && pnpm lint`) and execute manual smoke validation checklist in `specs/003-mcp-task-automation/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: Không phụ thuộc — chạy ngay.
- **Phase 2 (Foundational)**: Phụ thuộc Phase 1 — **CHẶN** toàn bộ User Stories (Phase 3–7).
- **Phase 3 (US1 - P1)** & **Phase 4 (US2 - P1)**: Phụ thuộc Phase 2; US2 có thể phát triển song song với US1 hoặc nối tiếp ngay sau US1 để hoàn thành MVP.
- **Phase 5 (US3 - P2)**: Phụ thuộc Phase 4 (tái sử dụng `McpCreateTaskUseCase` cho từng phần tử trong lô).
- **Phase 6 (US4 - P2)**: Phụ thuộc Phase 2 (độc lập với US1/US2/US3, có thể chạy song song).
- **Phase 7 (US5 - P3)**: Phụ thuộc Phase 2 (độc lập với US2/US3/US4, có thể chạy song song).
- **Phase 8 (Polish)**: Phụ thuộc các User Story mục tiêu đã hoàn tất.

### Parallel Opportunities

- **Trong Phase 2**: T004, T005, T006, T007, T008, T010, T011, T012, T013, T014 đều nằm ở các file tách biệt và chạy song song được.
- **Trong Phase 6 (US4)**: Toàn bộ nhóm Frontend (T038, T039, T040) có thể chạy song song với Backend (T033, T035, T036, T037) ngay khi hợp đồng `contracts/token-management-api.yaml` đã chốt.
- **Giữa các User Stories sau Phase 2**: Có thể triển khai song song nhóm Backend MCP Tools (US1 → US2 → US3, US5) cùng lúc với nhóm Quản lý Token Backend + Frontend (US4).

---

## Parallel Example: User Story 4 (Token Management)

```bash
# Chạy song song Backend DTO/Tests và Frontend Types/Hooks/Modal:
Task: "T033 [P] [US4] Write unit tests for token use cases in tests/modules/mcp/test_token_use_cases.py"
Task: "T035 [P] [US4] Create Pydantic DTOs in modules/mcp/dtos/token_dtos.py"
Task: "T038 [P] [US4] Define TypeScript interfaces in web/src/features/mcp/types.ts"
Task: "T039 [P] [US4] Implement TanStack Query v5 hooks in web/src/features/mcp/api/"
Task: "T040 [P] [US4] Build CreateMcpTokenModal in web/src/features/mcp/components/create-mcp-token-modal.tsx"
```

---

## Implementation Strategy

### MVP First (Phase 1 + Phase 2 + US1 + US2 + US4 Backend)

1. Hoàn tất **Phase 1 (Setup)** và **Phase 2 (Foundational)**.
2. Hoàn tất **Phase 3 (US1)** và **Phase 4 (US2)** — AI Agent kết nối `/mcp`, tra cứu ngữ cảnh và tạo task đơn tự động.
3. Hoàn tất **Phase 6 (US4)** để nhóm trưởng tự tạo/thu hồi khóa MCP trực tiếp trên Meetly Web.
4. **STOP & VALIDATE**: Chạy kiểm thử theo `quickstart.md` để demo MVP sớm.

### Incremental Delivery

1. MVP (US1 + US2 + US4) → Nhóm trưởng kết nối AI Agent và tạo task tự động qua chat.
2. Thêm **Phase 5 (US3)** → Tạo hàng loạt tối đa 20 task từ kế hoạch/biên bản chat.
3. Thêm **Phase 7 (US5)** → Tìm kiếm task hiện có để tránh tạo trùng.
4. Hoàn tất **Phase 8 (Polish)** → Quét bảo mật log, xác nhận giới hạn 6 tools v1 và chạy toàn bộ quality gates.
