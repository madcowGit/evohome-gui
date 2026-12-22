"""Authentication token storage for Evohome."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256

from aiohttp import ClientSession
from evohomeasync import AbstractSessionManager
from evohomeasync.schemas import TccFailureCode
from evohomeasync2 import AbstractTokenManager
from evohomeasync2.auth import CREDS_USER_PASSWORD, OAUTH_GRANT_TYPE
from evohomeasync2.schemas.const import TccOAuthError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

STORAGE_VERSION = 1


class EvohomeTokenManager(AbstractTokenManager, AbstractSessionManager):
    """Persist Evohome credentials for both Evohome APIs in Home Assistant storage."""

    def __init__(
        self,
        hass: HomeAssistant,
        username: str,
        password: str,
        websession: ClientSession,
    ) -> None:
        """Initialize token storage."""
        super().__init__(username, password, websession)
        username_hash = sha256(username.casefold().encode()).hexdigest()
        self._store = Store(hass, STORAGE_VERSION, f"{DOMAIN}_{username_hash}")
        self._store_initialized = False

    async def _async_load_credentials(self) -> None:
        """Load cached OAuth tokens and legacy API session ID."""
        if self._store_initialized:
            return

        cache = await self._store.async_load()
        self._store_initialized = True
        if (
            not cache
            or cache.get("username", "").casefold() != self.client_id.casefold()
        ):
            return

        if cache.get("access_token"):
            self.import_access_token(cache)
        if cache.get("session_id"):
            self.import_session_id(cache)

    async def get_access_token(self) -> str:
        """Load a cached token before requesting a fresh one."""
        await self._async_load_credentials()
        return await super().get_access_token()

    async def get_session_id(self) -> str:
        """Load a cached session ID before requesting a fresh one."""
        await self._async_load_credentials()
        return await super().get_session_id()

    def _is_bad_credentials(
        self, data: Mapping[str, str], code: str | None
    ) -> bool:
        """Recognize invalid credentials from either API."""
        if (
            code == TccOAuthError.INVALID_GRANT
            and data.get(OAUTH_GRANT_TYPE)
            == CREDS_USER_PASSWORD[OAUTH_GRANT_TYPE]
        ):
            return True
        return code == TccFailureCode.EMAIL_OR_PASSWORD_INCORRECT

    async def _async_save_credentials(self, credentials: dict[str, str]) -> None:
        """Save credentials without replacing the other API's cached credentials."""
        cache = await self._store.async_load()
        if (
            not cache
            or cache.get("username", "").casefold() != self.client_id.casefold()
        ):
            cache = {"username": self.client_id}
        cache.update(credentials)
        await self._store.async_save(cache)

    async def save_access_token(self) -> None:
        """Save the access token and refresh token."""
        await self._async_save_credentials(self.export_access_token())

    async def save_session_id(self) -> None:
        """Save the legacy API session ID and expiry."""
        await self._async_save_credentials(self.export_session_id())
