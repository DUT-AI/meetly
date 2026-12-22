import json
from typing import Any

from mcp.types import CallToolResult, TextContent
from pydantic import BaseModel, ValidationError

from modules.mcp.domain.enums import McpErrorCode
from modules.mcp.dtos.tool_dtos import McpErrorDTO


def ok_tool_result(dto: BaseModel) -> CallToolResult:
    """Wrap a Pydantic DTO into a structured MCP CallToolResult."""
    data = dto.model_dump(mode="json")
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(data, ensure_ascii=False))],
        structured_content=data,
        is_error=False,
    )


def error_tool_result(error: McpErrorDTO) -> CallToolResult:
    """Wrap a structured business error into an MCP error CallToolResult."""
    data = error.model_dump(mode="json")
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(data, ensure_ascii=False))],
        structured_content=data,
        is_error=True,
    )


def validation_error_result(exc: ValidationError) -> CallToolResult:
    """Convert a Pydantic ValidationError into a structured MCP error result."""
    errors = exc.errors()
    first: dict[str, Any] = dict(errors[0]) if errors else {}
    loc = first.get("loc") or ()
    field_name = ".".join(str(part) for part in loc) if loc else None
    return error_tool_result(
        McpErrorDTO(
            code=McpErrorCode.VALIDATION_ERROR,
            field=field_name,
            message=str(first.get("msg") or "Dữ liệu đầu vào không hợp lệ."),
        )
    )
