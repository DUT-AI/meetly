# MCP Tools Contract: Meetly Remote MCP Server (v1)

**Endpoint**: `POST /mcp` (Streamable HTTP — MCP Specification 2025-03-26+)  
**Authentication**: `Authorization: Bearer mtly_mcp_<token>` (bắt buộc cho mọi request)  
**Write Boundary (v1)**: Chỉ hỗ trợ tra cứu ngữ cảnh và **tạo mới task** (đơn lẻ & hàng loạt). Không cung cấp công cụ cập nhật hay xóa task.

---

## 1. `list_workspaces`

Liệt kê tất cả Workspace mà người dùng sở hữu khóa MCP đang là thành viên.

- **Input**: `{}` (không cần tham số)
- **Output**:
```json
{
  "workspaces": [
    {
      "id": "ws_01...",
      "name": "DUT AI Club - Engineering",
      "role": "ADMIN"
    }
  ],
  "total": 1
}
```

---

## 2. `list_projects`

Liệt kê các Project trong một Workspace cụ thể mà người dùng có quyền truy cập.

- **Input**:
  - `workspace_id` (`string`, required): Mã định danh Workspace.
- **Output**:
```json
{
  "workspace_id": "ws_01...",
  "projects": [
    {
      "id": "proj_01...",
      "name": "Meetly Platform"
    }
  ],
  "total": 1
}
```
- **Errors**: `FORBIDDEN_WORKSPACE` (người dùng không thuộc Workspace hoặc Workspace không tồn tại — không tiết lộ sự tồn tại).

---

## 3. `list_workspace_members`

Liệt kê danh sách thành viên thuộc Workspace để AI Agent ánh xạ tên/email trong hội thoại sang `member_id` hợp lệ.

- **Input**:
  - `workspace_id` (`string`, required): Mã định danh Workspace.
  - `search` (`string`, optional): Lọc gần đúng theo tên hoặc email (case-insensitive).
- **Output**:
```json
{
  "workspace_id": "ws_01...",
  "members": [
    {
      "member_id": "mem_01...",
      "user_id": "usr_42",
      "name": "Nguyễn Huỳnh",
      "email": "huynh@dut.ai",
      "role": "ADMIN"
    }
  ],
  "total": 1
}
```
- **Errors**: `FORBIDDEN_WORKSPACE`.

---

## 4. `search_tasks`

Tìm kiếm/liệt kê các task hiện có trong một Project để AI Agent kiểm tra trùng lặp trước khi tạo mới.

- **Input**:
  - `workspace_id` (`string`, required)
  - `project_id` (`string`, required)
  - `search` (`string`, optional): Từ khóa tìm theo tiêu đề/mô tả.
  - `status` (`enum`, optional): `BACKLOG | TODO | IN_PROGRESS | IN_REVIEW | DONE`
  - `priority` (`enum`, optional): `LOW | MEDIUM | HIGH | URGENT`
  - `assignee_id` (`string`, optional): `member_id` của người thực hiện.
  - `limit` (`integer`, optional, default `20`, range `1..50`)
- **Output**:
```json
{
  "workspace_id": "ws_01...",
  "project_id": "proj_01...",
  "tasks": [
    {
      "id": "task_01...",
      "name": "Thiết kế API MCP Token",
      "status": "TODO",
      "priority": "HIGH",
      "assignee_ids": ["mem_01..."],
      "assignee_names": ["Nguyễn Huỳnh"],
      "due_date": "2026-12-26T17:00:00+00:00",
      "url": "<MEETLY_APP_URL>/workspaces/ws_01.../tasks/task_01..."
    }
  ],
  "total": 1
}
```
- **Errors**: `FORBIDDEN_WORKSPACE`, `PROJECT_NOT_FOUND`, `VALIDATION_ERROR`.

---

## 5. `create_task`

Tạo mới một task trong Project cụ thể, kích hoạt thông báo tiêu chuẩn của Meetly và ghi nhật ký kiểm toán MCP.

- **Input**:
  - `workspace_id` (`string`, required)
  - `project_id` (`string`, required)
  - `name` (`string`, required, `1..255` ký tự sau `strip()`)
  - `description` (`string`, optional, tối đa `10000` ký tự)
  - `status` (`enum`, optional, default `TODO`): `BACKLOG | TODO | IN_PROGRESS | IN_REVIEW | DONE`
  - `priority` (`enum`, optional, default `MEDIUM`): `LOW | MEDIUM | HIGH | URGENT`
  - `labels` (`list[string]`, optional, tối đa 20 nhãn)
  - `due_date` (`string`, optional): Chuỗi ngày/giờ chuẩn ISO-8601 (ví dụ: `2026-12-26T17:00:00+07:00` hoặc `2026-12-26`).
  - `assignee_ids` (`list[string]`, optional): Danh sách `member_id` thuộc cùng Workspace.
  - `idempotency_key` (`string`, optional, tối đa `128` ký tự): Khóa chống tạo trùng khi retry mạng.
- **Output**:
```json
{
  "id": "task_01...",
  "name": "Xây dựng màn hình quản lý MCP Token",
  "status": "TODO",
  "priority": "HIGH",
  "labels": ["mcp", "frontend"],
  "workspace_id": "ws_01...",
  "project_id": "proj_01...",
  "assignee_ids": ["mem_01..."],
  "due_date": "2026-12-26T10:00:00+00:00",
  "url": "<MEETLY_APP_URL>/workspaces/ws_01.../tasks/task_01...",
  "created_at": "2026-12-22T01:10:00+00:00"
}
```
- **Errors**: `FORBIDDEN_WORKSPACE`, `PROJECT_NOT_FOUND`, `INVALID_ASSIGNEE`, `INVALID_DUE_DATE`, `VALIDATION_ERROR`, `RATE_LIMITED`.

---

## 6. `create_tasks_batch`

Tạo hàng loạt từ 1 đến 20 task trong cùng một yêu cầu, xử lý độc lập từng phần tử (partial success) và gửi thông báo riêng lẻ cho từng task tạo thành công.

- **Input**:
  - `workspace_id` (`string`, required)
  - `project_id` (`string`, required): Project mặc định cho lô (mỗi phần tử vẫn có thể chỉ định `project_id` riêng thuộc cùng `workspace_id`).
  - `tasks` (`list[TaskItem]`, required, `min_length=1`, `max_length=20`): Mỗi phần tử có cùng schema thuộc tính của `create_task` (`name`, `description`, `status`, `priority`, `labels`, `due_date`, `assignee_ids`, `project_id` tùy chọn).
  - `idempotency_key` (`string`, optional, tối đa `128` ký tự)
- **Output**:
```json
{
  "total_requested": 2,
  "succeeded_count": 1,
  "failed_count": 1,
  "results": [
    {
      "index": 0,
      "success": true,
      "task": {
        "id": "task_01...",
        "name": "Viết unit test cho MCP auth",
        "status": "TODO",
        "priority": "MEDIUM",
        "url": "<MEETLY_APP_URL>/workspaces/ws_01.../tasks/task_01..."
      },
      "error": null
    },
    {
      "index": 1,
      "success": false,
      "task": null,
      "error": {
        "code": "INVALID_DUE_DATE",
        "field": "due_date",
        "message": "Định dạng hạn hoàn thành không hợp lệ. Vui lòng dùng chuẩn ISO-8601 (ví dụ: 2026-12-26T17:00:00+07:00)."
      }
    }
  ]
}
```
- **Errors**: `BATCH_LIMIT_EXCEEDED` (vượt quá 20 task), `FORBIDDEN_WORKSPACE`, `RATE_LIMITED`.

---

## Chuẩn Lỗi Có Cấu trúc (`McpErrorDTO`)

Mọi lỗi nghiệp vụ trả về từ công cụ MCP đều dùng cấu trúc thống nhất để AI Agent tự điều chỉnh hoặc giải thích cho nhóm trưởng:

```json
{
  "code": "INVALID_ASSIGNEE",
  "field": "assignee_ids",
  "message": "Thành viên 'mem_999' không thuộc Workspace này. Hãy gọi list_workspace_members để lấy member_id hợp lệ."
}
```

Các mã lỗi chuẩn: `UNAUTHORIZED`, `TOKEN_REVOKED`, `TOKEN_EXPIRED`, `FORBIDDEN_WORKSPACE`, `PROJECT_NOT_FOUND`, `INVALID_ASSIGNEE`, `INVALID_DUE_DATE`, `BATCH_LIMIT_EXCEEDED`, `VALIDATION_ERROR`, `RATE_LIMITED`.
