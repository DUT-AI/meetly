# Data Model: MCP Server cho Tự động hóa Tạo Task qua AI Agent

**Feature**: `003-mcp-task-automation`  
**Date**: 2026-12-22

## 1. Thực thể Mới (Persistence Models — `modules/mcp/models/`)

### 1.1 `McpAccessTokenModel` (`mcp_access_tokens`)

Lưu trữ khóa truy cập cá nhân gắn cấp tài khoản người dùng (user-scoped) phục vụ xác thực Remote MCP Server.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | `String(36)` (ULID) | Primary Key | Mã định danh duy nhất của khóa |
| `user_id` | `String(64)` | Not Null, Indexed | Mã tài khoản người dùng Meetly sở hữu khóa |
| `name` | `String(100)` | Not Null | Tên gợi nhớ do người dùng đặt (ví dụ: "Cursor cá nhân") |
| `token_prefix` | `String(20)` | Not Null | Tiền tố hiển thị an toàn (ví dụ: `mtly_mcp_a1b2`) |
| `token_hash` | `String(64)` | Not Null, Unique, Indexed | Mã băm SHA-256 (hex) của chuỗi khóa gốc |
| `expires_at` | `DateTime(timezone=True)` | Nullable | Thời điểm hết hạn UTC (`NULL` nếu chọn không hết hạn) |
| `last_used_at` | `DateTime(timezone=True)` | Nullable | Thời điểm gọi công cụ MCP thành công gần nhất |
| `revoked_at` | `DateTime(timezone=True)` | Nullable | Thời điểm bị thu hồi (`NULL` nếu chưa thu hồi) |
| `created_at` | `DateTime(timezone=True)` | Not Null, Default `now(UTC)` | Thời điểm tạo khóa |
| `updated_at` | `DateTime(timezone=True)` | Not Null, Default `now(UTC)` | Thời điểm cập nhật gần nhất |

**Indexes**:
- `ux_mcp_access_tokens_token_hash` (UNIQUE trên `token_hash`)
- `ix_mcp_access_tokens_user_id_created_at` (COMPOSITE trên `user_id`, `created_at DESC`)

**Validation & Lifecycle Rules**:
- `name`: Bắt buộc, độ dài `1..100` ký tự sau khi `strip()`.
- Tùy chọn hạn sử dụng (`expires_in_days`): Chỉ nhận một trong các giá trị preset `30`, `90` (mặc định), `365`, hoặc `null` (không hết hạn).
- Trạng thái dẫn xuất (computed status):
  - `REVOKED` nếu `revoked_at IS NOT NULL`
  - `EXPIRED` nếu `revoked_at IS NULL` và `expires_at IS NOT NULL` và `expires_at <= now(UTC)`
  - `ACTIVE` trong các trường hợp còn lại.
- Chuyển trạng thái: `ACTIVE -> REVOKED` (một chiều, không thể khôi phục khóa đã thu hồi) hoặc `ACTIVE -> EXPIRED` (tự động theo thời gian thực).

---

### 1.2 `McpAuditLogModel` (`mcp_audit_logs`)

Ghi nhận nhật ký kiểm toán cho mọi thao tác ghi dữ liệu thực hiện qua MCP Server (FR-012, SC-006).

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| `id` | `String(36)` (ULID) | Primary Key | Mã bản ghi nhật ký |
| `user_id` | `String(64)` | Not Null, Indexed | Người dùng sở hữu khóa MCP |
| `token_id` | `String(36)` | FK -> `mcp_access_tokens.id` (`ON DELETE SET NULL`), Nullable, Indexed | Khóa MCP đã sử dụng |
| `tool_name` | `String(64)` | Not Null | Tên công cụ MCP (`create_task`, `create_tasks_batch`) |
| `workspace_id` | `String(36)` | Nullable, Indexed | Workspace mục tiêu |
| `project_id` | `String(36)` | Nullable, Indexed | Project mục tiêu |
| `task_id` | `String(36)` | Nullable, Indexed | Mã task được tạo (nếu thành công) |
| `status` | `String(16)` | Not Null | Kết quả (`SUCCESS` hoặc `FAILED`) |
| `error_code` | `String(64)` | Nullable | Mã lỗi chuẩn hóa nếu thất bại (ví dụ: `FORBIDDEN_WORKSPACE`, `INVALID_ASSIGNEE`) |
| `created_at` | `DateTime(timezone=True)` | Not Null, Default `now(UTC)`, Indexed | Thời điểm thực hiện |

**Indexes**:
- `ix_mcp_audit_logs_user_id_created_at` (COMPOSITE trên `user_id`, `created_at DESC`)
- `ix_mcp_audit_logs_task_id` (trên `task_id`)

---

## 2. Thực thể Tái sử dụng từ Các Module Hiện có (Read/Create via Interfaces)

Không tạo bảng trùng lặp và không truy cập ORM model trực tiếp chéo module (tuân thủ Constitution Nguyên tắc I):

- **Workspace** (`modules/workspaces/domain/interfaces.py`): Đọc danh sách Workspace mà `user_id` tham gia (`id`, `name`, `image_url`).
- **Project** (`modules/projects/domain/interfaces.py`): Đọc danh sách Project theo `workspace_id` và xác thực `project.workspace_id == workspace_id` (`id`, `name`, `workspace_id`).
- **Member** (`modules/members/domain/interfaces.py` + `ManageClient`): Đọc danh sách thành viên trong Workspace (`member_id`, `user_id`, `name`, `email`, `role`) và xác thực tư cách thành viên thời gian thực cho cả người gọi lẫn `assignee_ids`.
- **Task** (`modules/tasks/use_cases/task_use_cases.py`):
  - Tạo mới qua `CreateTaskUseCase` (tự động tính `position`, kiểm tra thành viên/assignee, gửi thông báo riêng lẻ từng task qua `NotificationDispatcher`).
  - Liệt kê/tìm kiếm qua `ListTasksUseCase` (lọc theo `workspace_id`, `project_id`, `status`, `assignee_id`, `search`, và lọc thêm theo `priority` ở tầng dịch vụ MCP).

## 3. Dữ liệu Tạm trên Redis (Ephemeral Keys)

| Key Pattern | Value | TTL | Purpose |
|-------------|-------|-----|---------|
| `mcp:idem:{user_id}:{idempotency_key}` | JSON serialized tool response | `300s` (5 phút) | Trả kết quả cũ khi AI Agent retry cùng yêu cầu |
| `mcp:ratelimit:{token_id}` | Sliding window counter | `60s` | Giới hạn 60 lời gọi công cụ/phút/khóa |
