# Phase 0 Research: MCP Server cho Tự động hóa Tạo Task qua AI Agent

**Feature**: `003-mcp-task-automation`  
**Date**: 2026-12-22

## 1. Remote MCP Transport & Server Mounting

- **Decision**: Sử dụng Official MCP Python SDK (`mcp>=1.10.0`, `FastMCP`) với giao thức **Streamable HTTP** (`stateless_http=True`, `json_response=True`) được mount trực tiếp vào ứng dụng FastAPI hiện có (`apps/api/main.py`) tại đường dẫn `/mcp`.
- **Rationale**:
  - Streamable HTTP là chuẩn hiện hành của Model Context Protocol cho Remote MCP Server qua HTTPS, hoạt động ổn định sau reverse proxy/load balancer và được hỗ trợ trực tiếp bởi Claude Desktop, Cursor, OpenAI/ChatGPT Agents, Gemini CLI và các chatbot nội bộ.
  - Mount trực tiếp trong Modular Monolith (`apps/api`) giúp tái sử dụng nguyên vẹn Dishka DI container, SQLAlchemy 2.0 Async connection pool, Redis và `NotificationDispatcher` (Zalo/Discord/Web Push) mà không phát sinh thêm container hay độ trễ gọi chéo mạng nội bộ.
  - Chế độ `stateless_http=True` cho phép scale ngang nhiều worker Uvicorn mà không cần sticky session.
- **Alternatives considered**:
  - *Dịch vụ microservice tách riêng (`apps/mcp`)*: Gây trùng lặp cấu hình DB/DI/Notification hoặc buộc gọi lại REST API nội bộ, tăng chi phí vận hành mà chưa cần thiết ở v1.
  - *Legacy HTTP+SSE transport*: Đã lỗi thời so với Streamable HTTP và dễ đứt kết nối qua proxy/CDN.
  - *Tự viết parser JSON-RPC 2.0*: Dễ lệch chuẩn MCP khi đặc tả giao thức cập nhật và tốn công bảo trì schema discovery (`tools/list`, `tools/call`).

## 2. Xác thực Remote MCP & Bảo mật Khóa Truy cập Cá nhân

- **Decision**: Sử dụng Personal Access Token dạng opaque với tiền tố nhận diện `mtly_mcp_` + 32 byte ngẫu nhiên (`secrets.token_urlsafe(32)`), truyền qua HTTP header `Authorization: Bearer <token>`. Cơ sở dữ liệu chỉ lưu `token_hash` (SHA-256 hex) và `token_prefix` (12 ký tự đầu để hiển thị); chuỗi khóa đầy đủ chỉ trả về **một lần duy nhất** khi tạo.
- **Rationale**:
  - Token ngẫu nhiên 256-bit băm bằng SHA-256 cho phép tra cứu theo chỉ mục DB trong <5ms, đồng thời bảo vệ hoàn toàn khóa gốc nếu dữ liệu bảng bị lộ.
  - Kiểm tra trực tiếp `revoked_at IS NULL` và `(expires_at IS NULL OR expires_at > now())` tại mỗi yêu cầu đảm bảo thu hồi có hiệu lực tức thì (<1 giây, vượt xa mục tiêu SC-005 <5 giây).
  - Khớp với quyết định làm rõ Q2 (gắn cấp tài khoản người dùng) và Q4 (tùy chọn hạn 30 ngày / 90 ngày mặc định / 1 năm / không hết hạn).
- **Alternatives considered**:
  - *JWT dài hạn*: Không thể thu hồi tức thì nếu không duy trì blacklist bổ sung trên Redis/DB.
  - *bcrypt/argon2 cho API token*: Quá chậm trên từng lệnh gọi công cụ MCP (chỉ phù hợp cho mật khẩu người dùng có entropy thấp, không cần thiết cho khóa ngẫu nhiên 256-bit).
  - *OAuth 2.1 Dynamic Client Registration*: Phức tạp quá mức cho v1 nội bộ/nhóm; có thể bổ sung song song ở v2 nếu mở rộng cho hệ sinh thái công cộng.

## 3. Phân quyền Thời gian thực & Tái sử dụng Nghiệp vụ Meetly

- **Decision**: Mọi công cụ MCP đều trích xuất `user_id` từ khóa truy cập đã xác thực và gọi qua các repository/use case hiện có (`IWorkspaceRepository`, `IProjectRepository`, `IMemberRepository`, `CreateTaskUseCase`, `ListTasksUseCase`) thông qua Dishka DI. Bổ sung kiểm tra `project.workspace_id == workspace_id` trước khi gọi `CreateTaskUseCase`.
- **Rationale**:
  - Đảm bảo 100% tính nhất quán với Hiến pháp dự án (Nguyên tắc I: không truy cập chéo ORM model trực tiếp) và nghiệp vụ hiện có (tính vị trí Kanban, xác thực thành viên, kích hoạt thông báo riêng lẻ từng task trên Web/Push/Zalo/Discord theo Q5).
  - Khi người dùng bị xóa khỏi một Workspace, truy vấn kiểm tra thành viên thời gian thực sẽ lập tức chặn truy cập Workspace đó mà không ảnh hưởng các Workspace khác.
- **Alternatives considered**:
  - *Lưu danh sách workspace được phép vào token lúc tạo*: Bị cũ (stale) ngay khi thành viên rời hoặc bị xóa khỏi Workspace, vi phạm FR-003 và Edge Case.

## 4. Xử lý Tạo Hàng loạt, Chống Trùng lặp (Retry) & Rate Limit

- **Decision**:
  - `create_tasks_batch` giới hạn cứng `1 <= len(tasks) <= 20`, xử lý tuần tự/độc lập từng phần tử (partial success) bằng `CreateTaskUseCase`, trả về danh sách kết quả theo đúng chỉ số (`index`, `success`, `task` hoặc `error`).
  - Hỗ trợ tham số tùy chọn `idempotency_key` lưu trên Redis (`mcp:idem:{user_id}:{key}`, TTL 300 giây) để trả lại kết quả cũ nếu AI Agent retry do lỗi mạng.
  - Áp dụng Redis sliding-window rate limit ở mức 60 yêu cầu công cụ / phút / token để ngăn vòng lặp AI Agent chạy mất kiểm soát.
- **Rationale**: Đáp ứng đầy đủ FR-008, FR-013, Q5 (thông báo riêng lẻ từng task) và bảo vệ hệ thống trước lỗi retry hoặc runaway agent loop.
- **Alternatives considered**:
  - *All-or-nothing transaction cho batch*: Một task lỗi định dạng ngày sẽ hủy cả 19 task hợp lệ khác, trái ngược với Acceptance Scenario 2 của User Story 3.

## 5. Nhật ký Kiểm toán (Audit Logging) & Đường dẫn Task

- **Decision**: Tạo bảng `mcp_audit_logs` trong PostgreSQL ghi nhận mọi lệnh tạo task (`user_id`, `token_id`, `tool_name`, `workspace_id`, `project_id`, `task_id`, `status`, `error_code`, `created_at`). Đường dẫn trực tiếp tới task được xây dựng thống nhất từ `notification_settings.app_url` theo mẫu `{app_url}/workspaces/{workspace_id}/tasks/{task_id}`.
- **Rationale**: Đáp ứng FR-009, FR-012 và SC-006 (truy vết 100% task tạo qua MCP) đồng thời tái sử dụng cấu hình `app_url` sẵn có của Meetly.
