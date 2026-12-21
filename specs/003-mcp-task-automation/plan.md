# Implementation Plan: MCP Server cho Tự động hóa Tạo Task qua AI Agent

**Branch**: `003-mcp-task-automation` | **Date**: 2026-12-22 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-mcp-task-automation/spec.md`

## Summary

Xây dựng Remote MCP Server (tuân thủ Model Context Protocol qua Streamable HTTP) tích hợp trực tiếp vào Modular Monolith của Meetly (`apps/api`), cho phép AI Agent xác thực bằng Personal Access Token cấp tài khoản người dùng (`mtly_mcp_...`), tra cứu ngữ cảnh (Workspace, Project, Thành viên, Task hiện có) và tự động tạo task đơn lẻ hoặc hàng loạt (tối đa 20 task/lần, xử lý độc lập từng mục) mà không cho phép sửa/xóa task trong v1. Toàn bộ thao tác tái sử dụng `CreateTaskUseCase` và `ListTasksUseCase` qua Dishka DI để bảo toàn phân quyền thời gian thực, vị trí Kanban và thông báo riêng lẻ từng task, đồng thời bổ sung giao diện quản lý khóa MCP trên Next.js và bảng nhật ký kiểm toán `mcp_audit_logs`.

## Technical Context

**Language/Version**: Python 3.12 (Backend), TypeScript 5 / Next.js 14 App Router (Frontend)  
**Primary Dependencies**: FastAPI, Dishka DI, SQLAlchemy 2.0 Async, Alembic, Pydantic v2, Redis, Official MCP Python SDK (`mcp>=1.10.0`, FastMCP Streamable HTTP); TanStack Query v5, TailwindCSS, Radix UI (Frontend)  
**Storage**: PostgreSQL (bảng mới `mcp_access_tokens`, `mcp_audit_logs`) + Redis (idempotency cache TTL 5 phút, sliding-window rate limit 60 req/phút/token)  
**Testing**: `pytest`, `pytest-asyncio`, `httpx` (AsyncClient / ASGI), `aiosqlite` / PostgreSQL test DB; `pnpm tsc --noEmit` & `pnpm lint` cho Frontend  
**Target Platform**: Linux Docker / Uvicorn ASGI server (Remote MCP qua HTTPS tại `/mcp`) và trình duyệt web (UI quản lý khóa)  
**Project Type**: Modular Monolith Web Application (Backend Python + Frontend Next.js)  
**Performance Goals**: Xác thực khóa MCP < 20ms; hoàn tất tạo 1 task qua MCP < 1s phía server (đáp ứng tổng thời gian end-to-end < 15s theo SC-001); thu hồi khóa có hiệu lực tức thì < 1s (SC-005 < 5s)  
**Constraints**: Chỉ phơi bày 6 công cụ MCP read + create-only trong v1 (tuyệt đối không có update/delete); giới hạn lô tối đa 20 task/lần; không lưu raw token trong DB hoặc log; không truy cập chéo ORM model giữa các module  
**Scale/Scope**: Phục vụ nhóm trưởng và thành viên Meetly kết nối từ nhiều AI Agent (web/cloud, chatbot nội bộ, Cursor, Claude Desktop) với hàng chục đến hàng trăm người dùng đồng thời

## Constitution Check

*GATE: Evaluated before Phase 0 research and re-verified after Phase 1 design.*

| Principle | Gate Requirement | Status | Compliance Design |
|-----------|------------------|--------|-------------------|
| **I. Modular Monolith Architecture (Dishka DI)** | Nằm trong `modules/mcp/`, giao tiếp chéo module qua Dishka DI & repository/use-case interfaces, không truy cập ORM model chéo module | PASS | Tạo module độc lập `modules/mcp/` với `McpProvider` đăng ký trong `apps/api/di.py`; gọi `IWorkspaceRepository`, `IProjectRepository`, `IMemberRepository`, `CreateTaskUseCase`, `ListTasksUseCase`, `ManageClient` qua DI. |
| **II. Feature-Driven Frontend Isolation** | Code UI quản lý token nằm trong `web/src/features/mcp/`, dùng TanStack Query v5, Radix UI, TailwindCSS, `@/lib/api.ts` | PASS | Tạo feature `web/src/features/mcp/` (api, hooks, types, components) và tích hợp vào trang cài đặt tài khoản mà không rò rỉ logic sang feature khác. |
| **III. Explicit Contract & DTO Boundaries** | Mọi REST endpoint và MCP tool dùng Pydantic v2 DTO rõ ràng trong `modules/mcp/dtos/`, không rò rỉ raw dict | PASS | Định nghĩa đầy đủ DTO cho REST (`/api/v1/mcp/tokens`) và toàn bộ 6 MCP tools (`contracts/mcp-tools.md`, `contracts/token-management-api.yaml`). |
| **IV. Async & Resilient Background Pipelines** | Async I/O hoàn toàn; thông báo Zalo/Discord/Push chạy bất đồng bộ và fail gracefully | PASS | Tái sử dụng `CreateTaskUseCase` (đã bọc `NotificationDispatcher` an toàn); ghi `mcp_audit_logs` và cập nhật `last_used_at` bất đồng bộ, lỗi Redis idempotency/rate-limit fail-safe theo cấu hình. |
| **V. Test-Driven Verification & Quality Gates** | Bắt buộc có `pytest` (unit + integration) và `pnpm tsc --noEmit` / `pnpm lint` pass 0 lỗi | PASS | Kế hoạch bao gồm bộ test cho token lifecycle, auth middleware, real-time permission revocation, 6 MCP tools, batch partial failure, 20-item cap và audit logs. |

## Project Structure

### Documentation (this feature)

```text
specs/003-mcp-task-automation/
├── plan.md                              # File này (/speckit-plan)
├── research.md                          # Phase 0: Quyết định kỹ thuật & phân tích phương án
├── data-model.md                        # Phase 1: Schema bảng mcp_access_tokens, mcp_audit_logs & Redis keys
├── quickstart.md                        # Phase 1: Hướng dẫn chạy & kịch bản kiểm thử E2E
├── contracts/
│   ├── mcp-tools.md                     # Phase 1: Hợp đồng 6 công cụ Remote MCP & chuẩn lỗi
│   └── token-management-api.yaml        # Phase 1: OpenAPI 3.1 cho REST API quản lý khóa MCP
└── tasks.md                             # Phase 2: Sẽ tạo bởi /speckit-tasks
```

### Source Code (repository root)

```text
modules/mcp/
├── __init__.py
├── di.py                                # McpProvider (Dishka DI)
├── domain/
│   ├── __init__.py
│   ├── entities.py                      # McpAccessToken, McpAuditEntry
│   ├── enums.py                         # McpTokenStatus, McpAuditStatus, McpErrorCode
│   └── interfaces.py                    # IMcpTokenRepository, IMcpAuditRepository
├── dtos/
│   ├── __init__.py
│   ├── token_dtos.py                    # McpTokenCreateDTO, McpTokenResponseDTO, McpTokenCreatedResponseDTO
│   └── tool_dtos.py                     # Input/Output DTOs cho 6 MCP tools + McpErrorDTO
├── models/
│   ├── __init__.py
│   ├── access_token.py                  # SQLAlchemy McpAccessTokenModel
│   └── audit_log.py                     # SQLAlchemy McpAuditLogModel
├── repository/
│   ├── __init__.py
│   ├── token_repository.py              # Async SQLAlchemy repo (lookup by token_hash, list, revoke)
│   └── audit_repository.py              # Async SQLAlchemy repo ghi audit log
├── services/
│   ├── __init__.py
│   ├── token_crypto.py                  # Sinh token mtly_mcp_..., băm SHA-256, kiểm tra prefix
│   ├── guard_service.py                 # Redis idempotency & sliding-window rate limiter
│   └── mcp_server.py                    # FastMCP Streamable HTTP server + đăng ký 6 tools + Bearer auth middleware
└── use_cases/
    ├── __init__.py
    ├── token_use_cases.py               # CreateMcpTokenUseCase, ListMcpTokensUseCase, RevokeMcpTokenUseCase
    └── tool_use_cases.py                # Context lookup + CreateTask/BatchCreateTasks qua MCP + Audit

apps/api/
├── di.py                                # Đăng ký McpProvider()
├── main.py                              # Include mcp_router, mount Remote MCP app tại /mcp, import modules.mcp.models
└── routers/
    ├── __init__.py                      # Export mcp_router
    └── mcp.py                           # REST router /api/v1/mcp/tokens (Cookie auth CurrentUser)

migrations/versions/
└── <timestamp>_add_mcp_tokens_and_audit_logs.py  # Alembic migration thuận nghịch (upgrade + downgrade)

web/src/features/mcp/
├── api/
│   ├── use-get-mcp-tokens.ts
│   ├── use-create-mcp-token.ts
│   └── use-revoke-mcp-token.ts
├── components/
│   ├── mcp-tokens-card.tsx              # Danh sách khóa, trạng thái, nút thu hồi, hướng dẫn URL kết nối
│   └── create-mcp-token-modal.tsx       # Modal tạo khóa (tên + preset 30/90/365/vĩnh viễn + copy 1 lần)
└── types.ts

tests/modules/mcp/
├── test_token_use_cases.py              # Tạo, băm, hết hạn, thu hồi tức thì
├── test_mcp_tool_use_cases.py           # Phân quyền Workspace/Project, tạo đơn/lô, partial failure, >20 limit, audit log
└── test_mcp_http_protocol.py            # Kiểm thử tích hợp ASGI endpoint /mcp (Streamable HTTP + Bearer Auth)
```

**Structure Decision**: Tích hợp module `modules/mcp/` trực tiếp vào kiến trúc Modular Monolith hiện hữu của Meetly (`apps/api` + `modules/` + `web/src/features/`), mount Remote MCP Server tại `/mcp` trên cùng FastAPI app để tái sử dụng Dishka DI, PostgreSQL async pool, Redis và `NotificationDispatcher` mà không phát sinh hạ tầng thừa.

## Complexity Tracking

Không có vi phạm Hiến pháp dự án (Constitution Check đạt 5/5 nguyên tắc ở cả trước Phase 0 và sau Phase 1).
