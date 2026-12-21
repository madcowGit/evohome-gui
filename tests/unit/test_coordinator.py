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
