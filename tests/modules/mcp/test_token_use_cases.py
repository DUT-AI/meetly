from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from core.exceptions import NotFoundException
from modules.mcp.domain.entities import McpAccessTokenEntity
from modules.mcp.domain.enums import McpTokenStatus
from modules.mcp.domain.interfaces import IMcpTokenRepository
from modules.mcp.dtos.token_dtos import McpTokenCreateDTO
from modules.mcp.services.token_crypto import hash_mcp_token
from modules.mcp.use_cases.token_use_cases import (
    CreateMcpTokenUseCase,
    ListMcpTokensUseCase,
    RevokeMcpTokenUseCase,
)


class InMemoryMcpTokenRepository(IMcpTokenRepository):
    def __init__(self) -> None:
        self.tokens: dict[str, McpAccessTokenEntity] = {}
        self._seq = 0

    async def create(
        self,
        user_id: str,
        name: str,
        token_prefix: str,
        token_hash: str,
        expires_at: datetime | None = None,
    ) -> McpAccessTokenEntity:
        self._seq += 1
        now = datetime.now(UTC)
        entity = McpAccessTokenEntity(
            id=f"tok_{self._seq:04d}",
            user_id=user_id,
            name=name,
            token_prefix=token_prefix,
            token_hash=token_hash,
            expires_at=expires_at,
            last_used_at=None,
            revoked_at=None,
            created_at=now,
            updated_at=now,
        )
        self.tokens[entity.id] = entity
        return entity

    async def get_by_hash(self, token_hash: str) -> McpAccessTokenEntity | None:
        for t in self.tokens.values():
            if t.token_hash == token_hash:
                return t
        return None

    async def list_by_user(self, user_id: str) -> list[McpAccessTokenEntity]:
        return sorted(
            [t for t in self.tokens.values() if t.user_id == user_id],
            key=lambda x: x.created_at,
            reverse=True,
        )

    async def get_by_id_for_user(
        self, token_id: str, user_id: str
    ) -> McpAccessTokenEntity | None:
        t = self.tokens.get(token_id)
        if t and t.user_id == user_id:
            return t
        return None

    async def revoke(
        self, token_id: str, user_id: str, revoked_at: datetime
    ) -> McpAccessTokenEntity | None:
        t = self.tokens.get(token_id)
        if not t or t.user_id != user_id:
            return None
        if t.revoked_at is None:
            t.revoked_at = revoked_at
        return t

    async def touch_last_used_at(self, token_id: str, used_at: datetime) -> None:
        t = self.tokens.get(token_id)
        if t:
            t.last_used_at = used_at


@pytest.mark.asyncio
async def test_create_token_defaults_to_90_days_and_hashes_secret():
    repo = InMemoryMcpTokenRepository()
    uc = CreateMcpTokenUseCase(repo)

    payload = McpTokenCreateDTO(name="Cursor Lead")
    created = await uc.execute(user_id="user_1", payload=payload)

    assert created.name == "Cursor Lead"
    assert created.token.startswith("mtly_mcp_")
    assert created.status == McpTokenStatus.ACTIVE
    assert created.expires_at is not None
    delta = created.expires_at - created.created_at
    assert 89 <= delta.days <= 90

    stored = await repo.get_by_hash(hash_mcp_token(created.token))
    assert stored is not None
    assert stored.token_hash != created.token
    assert stored.token_prefix == created.token[:14]


@pytest.mark.asyncio
async def test_create_token_never_expires_and_list_hides_raw_secret():
    repo = InMemoryMcpTokenRepository()
    create_uc = CreateMcpTokenUseCase(repo)
    list_uc = ListMcpTokensUseCase(repo)

    created = await create_uc.execute(
        user_id="user_1",
        payload=McpTokenCreateDTO(name="Internal Bot", expires_in_days=None),
    )
    assert created.expires_at is None

    listed = await list_uc.execute(user_id="user_1")
    assert listed.total == 1
    assert listed.documents[0].id == created.id
    assert not hasattr(listed.documents[0], "token")


def test_token_create_dto_rejects_invalid_expiry_preset_and_blank_name():
    with pytest.raises(ValidationError):
        McpTokenCreateDTO(name="   ", expires_in_days=90)

    with pytest.raises(ValidationError):
        McpTokenCreateDTO(name="Bad Expiry", expires_in_days=45)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_revoke_token_immediately_and_blocks_cross_user_revoke():
    repo = InMemoryMcpTokenRepository()
    create_uc = CreateMcpTokenUseCase(repo)
    revoke_uc = RevokeMcpTokenUseCase(repo)

    created = await create_uc.execute(
        user_id="user_1", payload=McpTokenCreateDTO(name="My Agent", expires_in_days=30)
    )

    with pytest.raises(NotFoundException):
        await revoke_uc.execute(token_id=created.id, user_id="other_user")

    revoked = await revoke_uc.execute(token_id=created.id, user_id="user_1")
    assert revoked.status == McpTokenStatus.REVOKED
    assert revoked.revoked_at is not None


def test_token_entity_status_detects_expired():
    now = datetime.now(UTC)
    expired_entity = McpAccessTokenEntity(
        id="tok_exp",
        user_id="user_1",
        name="Old Token",
        token_prefix="mtly_mcp_12345",
        token_hash="abc",
        expires_at=now - timedelta(seconds=5),
        last_used_at=None,
        revoked_at=None,
        created_at=now - timedelta(days=31),
        updated_at=now - timedelta(days=31),
    )
    assert expired_entity.status == McpTokenStatus.EXPIRED
