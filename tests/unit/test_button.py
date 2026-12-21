"""Tests for Evohome reset buttons."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.evohome_gui.button import (
    EvohomeSystemResetButton,
    EvohomeZoneResetButton,
)


@pytest.mark.asyncio
async def test_zone_reset_button_waits_and_refreshes() -> None:
    """Zone reset waits for the API command and refreshes state."""
    command = AsyncMock()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        reset=AsyncMock(return_value=command),
    )
    coordinator = MagicMock()
    coordinator.async_request_refresh = AsyncMock()

    await EvohomeZoneResetButton(coordinator, zone).async_press()

    zone.reset.assert_awaited_once()
    command.wait.assert_awaited_once()
    coordinator.async_request_refresh.assert_awaited_once()


@pytest.mark.asyncio
async def test_system_reset_button_waits_for_all_tasks() -> None:
    """System reset waits for every reset task returned by the library."""
    tasks = [AsyncMock(), AsyncMock()]
    system = SimpleNamespace(
        id="system-1",
        reset=AsyncMock(return_value=tasks),
    )
    coordinator = MagicMock()
    coordinator.async_request_refresh = AsyncMock()

    await EvohomeSystemResetButton(coordinator, system).async_press()

    system.reset.assert_awaited_once()
    for task in tasks:
        task.wait.assert_awaited_once()
    coordinator.async_request_refresh.assert_awaited_once()
