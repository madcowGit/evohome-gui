"""Tests for coordinator refresh behavior."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.evohome_gui.coordinator import EvohomeGuiCoordinator


@pytest.mark.asyncio
async def test_refresh_sets_up_client_and_updates_each_location() -> None:
    """Refresh location status after loading the account configuration."""
    locations = [SimpleNamespace(get_status=AsyncMock()) for _ in range(2)]
    client = SimpleNamespace(setup=AsyncMock(), locations=locations)
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.client = client

    assert await coordinator._async_update_data() is client

    client.setup.assert_awaited_once()
    for location in locations:
        location.get_status.assert_awaited_once()


@pytest.mark.asyncio
async def test_refresh_data_after_delay_waits_before_refresh(monkeypatch) -> None:
    """Immediate and delayed refresh methods request coordinator updates."""
    sleep = AsyncMock()
    monkeypatch.setattr(
        "custom_components.evohome_gui.coordinator.asyncio.sleep",
        sleep,
    )
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.async_request_refresh = AsyncMock()

    await coordinator.async_refresh_data()
    sleep.assert_not_awaited()
    await coordinator.async_refresh_data_after_delay(7)

    sleep.assert_awaited_once_with(7)
    assert coordinator.async_request_refresh.await_count == 2
