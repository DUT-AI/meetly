from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from modules.mcp.domain.enums import McpTokenStatus

ALLOWED_EXPIRY_DAYS = (30, 90, 365)


class McpTokenCreateDTO(BaseModel):
    """Payload to create a user-scoped MCP personal access token."""

    name: str = Field(..., min_length=1, max_length=100)
    expires_in_days: Literal[30, 90, 365] | None = Field(
        default=90,
        description="Expiration preset in days (30, 90 default, 365) or null for never expiring.",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Tên khóa không được để trống.")
        if len(cleaned) > 100:
            raise ValueError("Tên khóa không được vượt quá 100 ký tự.")
        return cleaned


class McpTokenResponseDTO(BaseModel):
    """Public metadata for an MCP personal access token (never includes raw token)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    token_prefix: str
    status: McpTokenStatus
    expires_at: datetime | None = None
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime


class McpTokenCreatedResponseDTO(McpTokenResponseDTO):
    """Returned once upon token creation with the raw secret token."""

    token: str
    mcp_endpoint_path: str = "/mcp"


class McpTokenListResponseDTO(BaseModel):
    """List response for user's MCP personal access tokens."""

    documents: list[McpTokenResponseDTO]
    total: int
    mcp_endpoint_path: str = "/mcp"
