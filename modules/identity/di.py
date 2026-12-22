from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from modules.identity.client.auth_client import AuthClient
from modules.identity.client.manage_client import ManageClient
from modules.identity.contracts import IIdentityGateway
from modules.identity.domain.interfaces import IUserLoginRepository
from modules.identity.repository.user_login_repository import SqlUserLoginRepository
from modules.identity.use_cases import (
    GetMeUseCase,
    GetUserOptionsUseCase,
    GetUserProfileUseCase,
    LoginUseCase,
)


class IdentityProvider(Provider):
    """Dishka DI Provider for Identity & Auth feature module."""

    scope = Scope.REQUEST

    @provide(scope=Scope.APP)
    def get_auth_client(self) -> AuthClient:
        return AuthClient()

    @provide(scope=Scope.APP)
    def get_manage_client(self) -> ManageClient:
        return ManageClient()

    @provide(scope=Scope.APP)
    def get_identity_gateway(self, manage_client: ManageClient) -> IIdentityGateway:
        return manage_client

    @provide
    def get_user_login_repository(self, session: AsyncSession) -> IUserLoginRepository:
        return SqlUserLoginRepository(session)

    login_uc = provide(LoginUseCase)
    get_me_uc = provide(GetMeUseCase)
    get_user_options_uc = provide(GetUserOptionsUseCase)
    get_user_profile_uc = provide(GetUserProfileUseCase)
