"""Tests for Evohome token management."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.evohome_gui.auth import EvohomeTokenManager


@pytest.mark.asyncio
async def test_cached_token_is_loaded_before_authentication() -> None:
    """A valid stored token should avoid another password login."""
    cache = {
        "username": "user@example.com",
        "access_token": "cached-access-token",
        "access_token_expires": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
        "refresh_token": "cached-refresh-token",
    }
    store = AsyncMock()
    store.async_load.return_value = cache

    with patch("custom_components.evohome_gui.auth.Store", return_value=store):
        manager = EvohomeTokenManager(
            AsyncMock(), "user@example.com", "password", AsyncMock()
        )

    token = await manager.get_access_token()

    assert token == "cached-access-token"
    store.async_load.assert_awaited_once()
    store.async_save.assert_not_awaited()
