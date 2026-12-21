# Quickstart & Validation Guide: Meetly Remote MCP Server

**Feature**: `003-mcp-task-automation`  
**Contracts**: [mcp-tools.md](contracts/mcp-tools.md) | [token-management-api.yaml](contracts/token-management-api.yaml)  
**Data Model**: [data-model.md](data-model.md)

## 1. Prerequisites

- PostgreSQL 16+, Redis 7+, Python 3.12 (`uv`), Node.js 20+ (`pnpm`)
- Đã cài đặt dependency `mcp>=1.10.0` trong `pyproject.toml`
- Đã chạy migration Alembic tạo 2 bảng `mcp_access_tokens` và `mcp_audit_logs`:

```bash
make migrate
```

## 2. Chạy Backend API & Frontend

```bash
# Terminal 1: Backend API (bao gồm Remote MCP endpoint tại /mcp)
make dev-api

# Terminal 2: Frontend Next.js (bao gồm giao diện quản lý MCP Access Token)
make dev-web
```

## 3. Kiểm thử Tự động (Quality Gates)

```bash
# Backend unit & integration tests (MCP auth, permissions, single/batch task creation, audit log)
uv run pytest tests/modules/mcp -v

# Full backend test suite + static checks
uv run pytest
uv run ruff check modules/mcp apps/api/routers/mcp.py tests/modules/mcp

# Frontend type-check & lint
cd web && pnpm tsc --noEmit && pnpm lint
```

## 4. Kịch bản Xác thực End-to-End (Manual / Client Smoke Test)

### Kịch bản A: Tạo khóa truy cập MCP & Kết nối AI Agent (US1, US4)
1. Đăng nhập Meetly Web, mở phần quản lý **MCP Access Tokens** (theo `contracts/token-management-api.yaml`).
2. Tạo khóa mới tên `"Test Agent"`, giữ thời hạn mặc định `90 ngày`. Sao chép chuỗi khóa `mtly_mcp_...` hiển thị một lần duy nhất.
3. Cấu hình AI Agent (Cursor / Claude Desktop / MCP Inspector) kết nối tới Remote MCP endpoint `<MEETLY_API_URL>/mcp` kèm header `Authorization: Bearer <token>`.
4. Gọi `tools/list` → xác nhận đúng 6 công cụ v1 được công bố (`list_workspaces`, `list_projects`, `list_workspace_members`, `search_tasks`, `create_task`, `create_tasks_batch`) và **không có** công cụ sửa/xóa task.
5. Gọi `list_workspaces`, `list_projects`, `list_workspace_members` → xác nhận chỉ trả về dữ liệu thuộc quyền truy cập của tài khoản.

### Kịch bản B: Tạo Task Đơn & Hàng loạt + Thông báo + Nhật ký (US2, US3, US5)
1. Gọi `search_tasks` với từ khóa mẫu để kiểm tra danh sách task hiện có.
2. Gọi `create_task` chỉ với `workspace_id`, `project_id`, `name` → xác nhận task được tạo với `status=TODO`, `priority=MEDIUM`, trả về `url` mở trực tiếp được trên Meetly và xuất hiện bản ghi `SUCCESS` trong `mcp_audit_logs`.
3. Gọi `create_tasks_batch` gồm 3 task (2 hợp lệ + 1 cố tình sai `due_date` hoặc `assignee_ids`) → xác nhận `succeeded_count=2`, `failed_count=1`, 2 task hợp lệ xuất hiện trên Kanban kèm thông báo riêng lẻ từng task, phần tử lỗi trả mã lỗi có cấu trúc.
4. Gọi `create_tasks_batch` với 21 task → xác nhận bị từ chối với mã `BATCH_LIMIT_EXCEEDED`.

### Kịch bản C: Thu hồi Khóa Tức thì & Chặn Truy cập Trái phép (US4)
1. Thu hồi khóa `"Test Agent"` trên giao diện hoặc qua `DELETE /api/v1/mcp/tokens/{token_id}`.
2. Gửi lại lệnh `list_workspaces` bằng khóa vừa thu hồi trong vòng 5 giây → xác nhận bị từ chối ngay lập tức (`TOKEN_REVOKED` / HTTP 401).
3. Thử gọi `create_task` vào `workspace_id` mà tài khoản không tham gia bằng một khóa hợp lệ khác → xác nhận bị từ chối (`FORBIDDEN_WORKSPACE`) và không tiết lộ thông tin Workspace.
