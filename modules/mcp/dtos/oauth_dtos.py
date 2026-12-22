from pydantic import BaseModel, Field


class OAuthClientRegistrationRequestDTO(BaseModel):
    client_name: str = Field(default="MCP AI Client", max_length=120)
    redirect_uris: list[str] = Field(min_length=1)
    grant_types: list[str] = Field(
        default_factory=lambda: ["authorization_code", "refresh_token"]
    )
    response_types: list[str] = Field(default_factory=lambda: ["code"])
    token_endpoint_auth_method: str = Field(default="none")
    scope: str = Field(default="mcp:tools")


class OAuthClientRegistrationResponseDTO(BaseModel):
    client_id: str
    client_secret: str | None = None
    client_name: str
    redirect_uris: list[str]
    grant_types: list[str]
    response_types: list[str]
    token_endpoint_auth_method: str
    client_id_issued_at: int
    client_secret_expires_at: int = 0


class OAuthClientInfoDTO(BaseModel):
    client_id: str
    client_name: str
    redirect_uri: str
    scope: str = "mcp:tools"


class OAuthApproveRequestDTO(BaseModel):
    client_id: str
    redirect_uri: str
    code_challenge: str
    code_challenge_method: str = "S256"
    state: str | None = None
    scope: str = "mcp:tools"


class OAuthApproveResponseDTO(BaseModel):
    redirect_url: str


class OAuthTokenResponseDTO(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    refresh_token: str | None = None
    scope: str = "mcp:tools"
