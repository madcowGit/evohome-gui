"""Tests for Evohome climate behavior."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from evohomeasync2 import SystemMode, ZoneMode
from homeassistant.components.climate import HVACMode
from homeassistant.const import ATTR_TEMPERATURE
from homeassistant.exceptions import HomeAssistantError

from custom_components.evohome_gui.climate import (
    EvohomeSystemClimate,
    EvohomeZoneClimate,
    async_setup_entry,
)


@pytest.mark.asyncio
async def test_set_temperature_waits_for_command_and_refreshes() -> None:
    """Wait for Evohome to confirm a setpoint, then refresh immediately."""
    command = AsyncMock()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        setpoint_capabilities={"value_resolution": 0.5},
        set_temperature=AsyncMock(return_value=command),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    await entity.async_set_temperature(**{ATTR_TEMPERATURE: 20})

    command.wait.assert_awaited_once()
    coordinator.async_refresh_data.assert_awaited_once()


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
        setpoint_capabilities={"value_resolution": 0.5},
        set_temperature=AsyncMock(return_value=off_command),
        reset=AsyncMock(return_value=on_command),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    await entity.async_set_hvac_mode(HVACMode.OFF)
    zone.set_temperature.assert_awaited_once_with(5)
    off_command.wait.assert_awaited_once()

    await entity.async_set_hvac_mode(HVACMode.HEAT)
    zone.reset.assert_awaited_once()
    on_command.wait.assert_awaited_once()
    assert coordinator.async_refresh_data.await_count == 2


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
        setpoint_capabilities={"value_resolution": 0.5},
        target_heat_temperature=21,
        next_switchpoint=next_switchpoint,
        tcs=SimpleNamespace(mode=SystemMode.AUTO),
        mode=ZoneMode.FOLLOW_SCHEDULE,
        reset=AsyncMock(return_value=follow_command),
        set_temperature=AsyncMock(side_effect=[temporary_command, permanent_command]),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    assert entity.precision == 0.1
    assert entity.target_temperature_step == 0.5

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


def test_zone_climate_exposes_precise_current_temperature() -> None:
    """Read current temperature from the coordinator's legacy API values."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        setpoint_capabilities={"value_resolution": 0.5},
    )
    coordinator = MagicMock()
    coordinator.get_zone_temperature.return_value = 19.7
    entity = EvohomeZoneClimate(coordinator, zone)

    assert entity.current_temperature == 19.7
    coordinator.get_zone_temperature.assert_called_once_with(zone)


def test_system_climate_averages_precise_zone_temperatures() -> None:
    """Calculate the system average from the higher-precision zone readings."""
    zones = [SimpleNamespace(id="zone-1"), SimpleNamespace(id="zone-2")]
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="House"),
        zones=zones,
        allowed_modes=[],
    )
    coordinator = MagicMock()
    coordinator.get_zone_temperature.side_effect = [20.1, 21.4]
    entity = EvohomeSystemClimate(coordinator, system)

    assert entity.current_temperature == 20.8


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
    coordinator.async_refresh_data = AsyncMock()
    entity = EvohomeSystemClimate(coordinator, system)

    assert entity.precision == 0.1
    assert entity.preset_mode == "eco"

    await entity.async_set_preset_mode("eco")
    system.set_mode.assert_awaited_once_with(SystemMode.AUTO_WITH_ECO)
    eco_command.wait.assert_awaited_once()

    await entity.async_set_hvac_mode(HVACMode.OFF)
    system.set_heatingoff.assert_awaited_once()
    assert coordinator.async_refresh_data.await_count == 2


@pytest.mark.asyncio
async def test_temporary_zone_temperature_reuses_override_until() -> None:
    """Preserve the zone override end time when changing a temporary setpoint."""
    command = AsyncMock()
    until = object()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        setpoint_capabilities={"value_resolution": 0.5},
        mode=ZoneMode.TEMPORARY_OVERRIDE,
        until=until,
        set_temperature=AsyncMock(return_value=command),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    await entity.async_set_temperature(**{ATTR_TEMPERATURE: 18.5})

    zone.set_temperature.assert_awaited_once_with(18.5, until=until)
    command.wait.assert_awaited_once()
    coordinator.async_refresh_data.assert_awaited_once()


@pytest.mark.asyncio
async def test_zone_controls_reject_missing_temperature_and_unknown_hvac() -> None:
    """Zone commands should fail clearly for invalid state or HVAC input."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        setpoint_capabilities={"value_resolution": 0.5},
        target_heat_temperature=None,
        mode=ZoneMode.FOLLOW_SCHEDULE,
        tcs=SimpleNamespace(mode=SystemMode.AUTO),
        set_temperature=AsyncMock(),
        reset=AsyncMock(),
    )
    entity = EvohomeZoneClimate(MagicMock(), zone)

    with pytest.raises(HomeAssistantError, match="no target temperature"):
        await entity.async_set_preset_mode("permanent")

    await entity.async_set_temperature()
    with pytest.raises(HomeAssistantError, match="Unsupported Evohome HVAC mode"):
        await entity.async_set_hvac_mode(HVACMode.DRY)


@pytest.mark.asyncio
async def test_system_heat_mode_and_unsupported_mode() -> None:
    """System climate should resume Auto and reject unsupported HVAC modes."""
    auto_command = AsyncMock()
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="House"),
        zones=[],
        allowed_modes=[],
        mode=SystemMode.HEATING_OFF,
        set_auto=AsyncMock(return_value=auto_command),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data = AsyncMock()
    entity = EvohomeSystemClimate(coordinator, system)

    assert entity.hvac_mode == HVACMode.OFF

    await entity.async_set_hvac_mode(HVACMode.HEAT)
    system.set_auto.assert_awaited_once()
    auto_command.wait.assert_awaited_once()
    coordinator.async_refresh_data.assert_awaited_once()

    with pytest.raises(HomeAssistantError, match="Unsupported Evohome HVAC mode"):
        await entity.async_set_hvac_mode(HVACMode.DRY)


def test_zone_target_hvac_and_inherited_preset_properties() -> None:
    """Expose target temperature, off state, and inherited system presets."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        setpoint_capabilities={"value_resolution": 0.5},
        target_heat_temperature=5,
        tcs=SimpleNamespace(mode=SystemMode.AWAY),
        mode=ZoneMode.FOLLOW_SCHEDULE,
    )
    entity = EvohomeZoneClimate(MagicMock(), zone)

    assert entity.target_temperature == 5
    assert entity.hvac_mode == HVACMode.OFF
    assert entity.preset_mode == "away"

    zone.tcs.mode = SystemMode.AUTO
    zone.mode = ZoneMode.TEMPORARY_OVERRIDE
    assert entity.preset_mode == "temporary"


@pytest.mark.asyncio
async def test_setup_entry_creates_zone_and_system_climate_entities() -> None:
    """Register one climate entity for each zone and control system."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        setpoint_capabilities={"value_resolution": 0.5},
        target_heat_temperature=20,
    )
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="House"),
        zones=[zone],
        allowed_modes=[SystemMode.AUTO],
    )
    coordinator = SimpleNamespace(
        data=SimpleNamespace(
            locations=[SimpleNamespace(gateways=[SimpleNamespace(systems=[system])])]
        )
    )
    entry = SimpleNamespace(runtime_data=coordinator)
    add_entities = MagicMock()

    await async_setup_entry(MagicMock(), entry, add_entities)

    (entities,), _ = add_entities.call_args
    assert len(entities) == 2
    assert any(isinstance(entity, EvohomeZoneClimate) for entity in entities)
    assert any(isinstance(entity, EvohomeSystemClimate) for entity in entities)
