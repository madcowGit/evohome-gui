"""Tests for Evohome reset buttons."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.evohome_gui.button import (
    EvohomeSystemResetButton,
    EvohomeSystemZonesResetButton,
    EvohomeZoneResetButton,
)
from custom_components.evohome_gui.const import ACTION_REFRESH_DELAY, DOMAIN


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
    coordinator.async_refresh_data_after_delay = AsyncMock()

    button = EvohomeZoneResetButton(coordinator, zone)

    assert button.device_info is not None
    assert button.device_info["identifiers"] == {(DOMAIN, "zone-1")}
    assert button.device_info["name"] == "Living room"
    assert button.name == "Reset zone"
    assert button.has_entity_name

    await button.async_press()
    zone.reset.assert_awaited_once()
    command.wait.assert_awaited_once()
    coordinator.async_refresh_data_after_delay.assert_awaited_once_with(
        ACTION_REFRESH_DELAY
    )


@pytest.mark.asyncio
async def test_system_reset_button_waits_for_all_tasks() -> None:
    """System reset sets Auto and waits for every override-reset task."""
    tasks = [AsyncMock() for _ in range(4)]
    zones = [
        SimpleNamespace(reset=AsyncMock(return_value=tasks[1])),
        SimpleNamespace(reset=AsyncMock(return_value=tasks[2])),
    ]
    hotwater = SimpleNamespace(reset=AsyncMock(return_value=tasks[3]))
    system = SimpleNamespace(
        id="system-1",
        set_auto=AsyncMock(return_value=tasks[0]),
        zones=zones,
        hotwater=hotwater,
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data_after_delay = AsyncMock()

    await EvohomeSystemResetButton(coordinator, system).async_press()

    system.set_auto.assert_awaited_once()
    for zone in zones:
        zone.reset.assert_awaited_once()
    hotwater.reset.assert_awaited_once()
    for task in tasks:
        task.wait.assert_awaited_once()
    coordinator.async_refresh_data_after_delay.assert_awaited_once_with(
        ACTION_REFRESH_DELAY
    )


@pytest.mark.asyncio
async def test_system_zones_reset_button_resets_all_zones_to_schedule() -> None:
    """Controller button resets each zone schedule and refreshes state."""
    tasks = [AsyncMock() for _ in range(2)]
    zones = [
        SimpleNamespace(reset=AsyncMock(return_value=task)) for task in tasks
    ]
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="Home"),
        zones=zones,
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data_after_delay = AsyncMock()

    button = EvohomeSystemZonesResetButton(coordinator, system)

    assert button.device_info is not None
    assert button.device_info["identifiers"] == {(DOMAIN, "system-1")}
    assert button.device_info["name"] == "Home"
    assert button.device_info["model"] == "Evohome Controller"
    assert button.name == "Reset all zones"
    assert button.has_entity_name

    await button.async_press()

    for zone in zones:
        zone.reset.assert_awaited_once()
    for task in tasks:
        task.wait.assert_awaited_once()
    coordinator.async_refresh_data_after_delay.assert_awaited_once_with(
        ACTION_REFRESH_DELAY
    )
