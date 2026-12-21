"""Tests for Evohome GUI integration setup and teardown."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import custom_components.evohome_gui as integration


@pytest.mark.asyncio
async def test_setup_entry_refreshes_and_forwards_platforms(monkeypatch) -> None:
    """Set up coordinator data before forwarding the config entry."""
    coordinator = MagicMock()
    coordinator.async_config_entry_first_refresh = AsyncMock()
    coordinator_class = MagicMock(return_value=coordinator)
    monkeypatch.setattr(integration, "EvohomeGuiCoordinator", coordinator_class)

    entry = MagicMock()
    hass = MagicMock()
    hass.config_entries.async_forward_entry_setups = AsyncMock()

    assert await integration.async_setup_entry(hass, entry)

    coordinator.async_config_entry_first_refresh.assert_awaited_once()
    assert entry.runtime_data is coordinator
    hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(
        entry, integration.PLATFORMS
    )
    entry.async_on_unload.assert_called_once()


@pytest.mark.asyncio
async def test_unload_entry_returns_platform_unload_result() -> None:
    """Unload the integration platforms and preserve the result."""
    hass = MagicMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=False)
    entry = SimpleNamespace()

    assert not await integration.async_unload_entry(hass, entry)

    hass.config_entries.async_unload_platforms.assert_awaited_once_with(
        entry, integration.PLATFORMS
    )


@pytest.mark.asyncio
async def test_reload_entry_reloads_the_config_entry() -> None:
    """Reload the config entry when its options change."""
    hass = MagicMock()
    hass.config_entries.async_reload = AsyncMock()
    entry = SimpleNamespace(entry_id="entry-1")

    await integration.async_reload_entry(hass, entry)

    hass.config_entries.async_reload.assert_awaited_once_with("entry-1")
