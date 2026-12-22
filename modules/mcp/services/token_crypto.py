import hashlib
import secrets

MCP_TOKEN_PREFIX = "mtly_mcp_"
DISPLAY_PREFIX_LENGTH = 14


def generate_mcp_token() -> tuple[str, str, str]:
    """Generate a new high-entropy MCP personal access token.

    Returns:
        (raw_token, token_prefix, token_hash)
    """
    raw_secret = secrets.token_urlsafe(32)
    raw_token = f"{MCP_TOKEN_PREFIX}{raw_secret}"
    token_prefix = raw_token[:DISPLAY_PREFIX_LENGTH]
    token_hash = hash_mcp_token(raw_token)
    return raw_token, token_prefix, token_hash


def hash_mcp_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest for an MCP access token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def is_valid_mcp_token_format(raw_token: str) -> bool:
    """Check whether a bearer string matches the Meetly MCP token format."""
    return (
        bool(raw_token)
        and raw_token.startswith(MCP_TOKEN_PREFIX)
        and len(raw_token) >= 24
    )
