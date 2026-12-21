"""Tests for Evohome climate behavior."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from evohomeasync2 import SystemMode, ZoneMode
from homeassistant.components.climate import HVACMode
from homeassistant.const import ATTR_TEMPERATURE

from custom_components.evohome_gui.climate import (
    EvohomeSystemClimate,
    EvohomeZoneClimate,
)
from custom_components.evohome_gui.const import ACTION_REFRESH_DELAY


@pytest.mark.asyncio
async def test_set_temperature_waits_for_command_and_refreshes() -> None:
    """Wait for Evohome to confirm a setpoint before refreshing state."""
    command = AsyncMock()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        set_temperature=AsyncMock(return_value=command),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data_after_delay = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    await entity.async_set_temperature(**{ATTR_TEMPERATURE: 20})

    command.wait.assert_awaited_once()
    coordinator.async_refresh_data_after_delay.assert_awaited_once_with(
        ACTION_REFRESH_DELAY
    )


@pytest.mark.asyncio
async def test_turning_zone_off_uses_minimum_setpoint() -> None:
    """A zone off command sets its minimum; on resumes its schedule."""
    off_command = AsyncMock()
    on_command = AsyncMock()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        set_temperature=AsyncMock(return_value=off_command),
        reset=AsyncMock(return_value=on_command),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data_after_delay = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    await entity.async_set_hvac_mode(HVACMode.OFF)
    zone.set_temperature.assert_awaited_once_with(5)
    off_command.wait.assert_awaited_once()

    await entity.async_set_hvac_mode(HVACMode.HEAT)
    zone.reset.assert_awaited_once()
    on_command.wait.assert_awaited_once()
    assert coordinator.async_refresh_data_after_delay.await_args_list == [
        call(ACTION_REFRESH_DELAY),
        call(ACTION_REFRESH_DELAY),
    ]


@pytest.mark.asyncio
async def test_zone_preset_modes_map_to_setpoint_modes() -> None:
    """Zone presets use FollowSchedule, temporary, and permanent modes."""
    follow_command = AsyncMock()
    temporary_command = AsyncMock()
    permanent_command = AsyncMock()
    next_switchpoint = object()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        target_heat_temperature=21,
        next_switchpoint=next_switchpoint,
        tcs=SimpleNamespace(mode=SystemMode.AUTO),
        mode=ZoneMode.FOLLOW_SCHEDULE,
        reset=AsyncMock(return_value=follow_command),
        set_temperature=AsyncMock(side_effect=[temporary_command, permanent_command]),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data_after_delay = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    await entity.async_set_preset_mode("temporary")
    zone.set_temperature.assert_awaited_once_with(
        21,
        until=next_switchpoint,
    )
    await entity.async_set_preset_mode("permanent")
    assert zone.set_temperature.await_count == 2
    zone.set_temperature.assert_any_await(21)

    await entity.async_set_preset_mode("none")
    zone.reset.assert_awaited_once()


@pytest.mark.asyncio
async def test_system_preset_and_hvac_mode_controls() -> None:
    """System climate controls expose and set Evohome operating modes."""
    eco_command = AsyncMock()
    heat_off_command = AsyncMock()
    auto_command = AsyncMock()
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="House"),
        zones=[],
        allowed_modes=[
            SystemMode.AUTO,
            SystemMode.AUTO_WITH_ECO,
            SystemMode.AWAY,
        ],
        mode=SystemMode.AUTO_WITH_ECO,
        set_mode=AsyncMock(return_value=eco_command),
        set_heatingoff=AsyncMock(return_value=heat_off_command),
        set_auto=AsyncMock(return_value=auto_command),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data_after_delay = AsyncMock()
    entity = EvohomeSystemClimate(coordinator, system)

    assert entity.preset_mode == "eco"

    await entity.async_set_preset_mode("eco")
    system.set_mode.assert_awaited_once_with(SystemMode.AUTO_WITH_ECO)
    eco_command.wait.assert_awaited_once()

    await entity.async_set_hvac_mode(HVACMode.OFF)
    system.set_heatingoff.assert_awaited_once()
    assert coordinator.async_refresh_data_after_delay.await_args_list == [
        call(ACTION_REFRESH_DELAY),
        call(ACTION_REFRESH_DELAY),
    ]
