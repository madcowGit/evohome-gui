"""Tests for Evohome reset buttons."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.evohome_gui.button import (
    EvohomeSystemResetButton,
    EvohomeZoneResetButton,
)
from custom_components.evohome_gui.const import DOMAIN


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
    coordinator.async_refresh_data = AsyncMock()

    button = EvohomeZoneResetButton(coordinator, zone)

    assert button.device_info is not None
    assert button.device_info["identifiers"] == {(DOMAIN, "zone-1")}
    assert button.device_info["name"] == "Living room"
    assert button.name == "Reset zone"
    assert button.has_entity_name

    await button.async_press()
    zone.reset.assert_awaited_once()
    command.wait.assert_awaited_once()
    coordinator.async_refresh_data.assert_awaited_once()


@pytest.mark.asyncio
async def test_system_reset_button_waits_for_all_tasks() -> None:
    """System reset delegates to evohome-async and waits for all tasks."""
    tasks = [AsyncMock(), AsyncMock()]
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="Home"),
        reset=AsyncMock(return_value=tasks),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data = AsyncMock()

    button = EvohomeSystemResetButton(coordinator, system)

    assert button.device_info is not None
    assert button.device_info["identifiers"] == {(DOMAIN, "system-1")}
    assert button.device_info["name"] == "Home"
    assert button.device_info["model"] == "Evohome Controller"
    assert button.name == "Reset system mode"
    assert button.has_entity_name

    await button.async_press()

    system.reset.assert_awaited_once()
    for task in tasks:
        task.wait.assert_awaited_once()
    coordinator.async_refresh_data.assert_awaited_once()
