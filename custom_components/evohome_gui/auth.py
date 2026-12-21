"""Authentication token storage for Evohome."""

from __future__ import annotations

from hashlib import sha256

from aiohttp import ClientSession
from evohomeasync2 import AbstractTokenManager
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

STORAGE_VERSION = 1


class EvohomeTokenManager(AbstractTokenManager):
    """Persist Evohome OAuth tokens in Home Assistant storage."""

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

    async def get_access_token(self) -> str:
        """Load a cached token before requesting a fresh one."""
        if not self._store_initialized:
            cache = await self._store.async_load()
            self._store_initialized = True
            if (
                cache
                and cache.get("username", "").casefold() == self.client_id.casefold()
            ):
                self.import_access_token(cache)

        return await super().get_access_token()

    async def save_access_token(self) -> None:
        """Save the access token and refresh token."""
        await self._store.async_save(
            {"username": self.client_id} | self.export_access_token()
        )
