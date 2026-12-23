"""Tests for Evohome token management."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from evohomeasync.schemas import TccFailureCode
from evohomeasync2.auth import CREDS_USER_PASSWORD, OAUTH_GRANT_TYPE
from evohomeasync2.schemas.const import TccOAuthError

from custom_components.evohome_gui.auth import EvohomeTokenManager


@pytest.mark.asyncio
async def test_cached_token_is_loaded_before_authentication() -> None:
    """A valid stored token should avoid another password login."""
    cache = {
        "username": "user@example.com",
        "access_token": "cached-access-token",
        "access_token_expires": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
        "refresh_token": "cached-refresh-token",
        "session_id": "cached-session-id",
        "session_id_expires": (datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
    }
    store = AsyncMock()
    store.async_load.return_value = cache

    with patch("custom_components.evohome_gui.auth.Store", return_value=store):
        manager = EvohomeTokenManager(
            AsyncMock(), "user@example.com", "password", AsyncMock()
        )

    token = await manager.get_access_token()
    session_id = await manager.get_session_id()

    assert token == "cached-access-token"
    assert session_id == "cached-session-id"
    store.async_load.assert_awaited_once()
    store.async_save.assert_not_awaited()


@pytest.mark.asyncio
async def test_saving_credentials_preserves_other_api_cache() -> None:
    """Saving either API's credentials must retain the other API's cache."""
    cache = {"username": "user@example.com", "access_token": "cached-access-token"}
    store = AsyncMock()
    store.async_load.return_value = cache

    with patch("custom_components.evohome_gui.auth.Store", return_value=store):
        manager = EvohomeTokenManager(
            AsyncMock(), "user@example.com", "password", AsyncMock()
        )

    with patch.object(
        manager,
        "export_session_id",
        return_value={
            "session_id": "new-session-id",
            "session_id_expires": "2030-01-01T00:00:00+00:00",
        },
    ):
        await manager.save_session_id()

    store.async_save.assert_awaited_once_with(
        {
            "username": "user@example.com",
            "access_token": "cached-access-token",
            "session_id": "new-session-id",
            "session_id_expires": "2030-01-01T00:00:00+00:00",
        }
    )


@pytest.mark.asyncio
async def test_saving_access_token_preserves_session_cache() -> None:
    """Saving the modern API token must retain the legacy API session."""
    cache = {
        "username": "user@example.com",
        "session_id": "cached-session-id",
        "session_id_expires": "2030-01-01T00:00:00+00:00",
    }
    store = AsyncMock()
    store.async_load.return_value = cache

    with patch("custom_components.evohome_gui.auth.Store", return_value=store):
        manager = EvohomeTokenManager(
            AsyncMock(), "user@example.com", "password", AsyncMock()
        )

    with patch.object(
        manager,
        "export_access_token",
        return_value={
            "access_token": "new-access-token",
            "refresh_token": "new-refresh-token",
            "access_token_expires": "2030-01-01T00:00:00+00:00",
        },
    ):
        await manager.save_access_token()

    store.async_save.assert_awaited_once_with(
        {
            "username": "user@example.com",
            "session_id": "cached-session-id",
            "session_id_expires": "2030-01-01T00:00:00+00:00",
            "access_token": "new-access-token",
            "refresh_token": "new-refresh-token",
            "access_token_expires": "2030-01-01T00:00:00+00:00",
        }
    )


@pytest.mark.asyncio
async def test_saving_credentials_replaces_cache_for_a_different_account() -> None:
    """Credentials from another account must not be merged into this account."""
    store = AsyncMock()
    store.async_load.return_value = {
        "username": "other@example.com",
        "access_token": "other-access-token",
    }

    with patch("custom_components.evohome_gui.auth.Store", return_value=store):
        manager = EvohomeTokenManager(
            AsyncMock(), "user@example.com", "password", AsyncMock()
        )

    await manager._async_save_credentials({"refresh_token": "new-refresh-token"})

    store.async_save.assert_awaited_once_with(
        {
            "username": "user@example.com",
            "refresh_token": "new-refresh-token",
        }
    )


def test_bad_credentials_recognizes_modern_and_legacy_errors() -> None:
    """Both OAuth and legacy login failures should trigger reauthentication."""
    with patch("custom_components.evohome_gui.auth.Store"):
        manager = EvohomeTokenManager(
            AsyncMock(), "user@example.com", "password", AsyncMock()
        )

    assert manager._is_bad_credentials(
        {OAUTH_GRANT_TYPE: CREDS_USER_PASSWORD[OAUTH_GRANT_TYPE]},
        TccOAuthError.INVALID_GRANT,
    )
    assert manager._is_bad_credentials(
        {},
        TccFailureCode.EMAIL_OR_PASSWORD_INCORRECT,
    )
    assert not manager._is_bad_credentials({}, "some_other_error")
