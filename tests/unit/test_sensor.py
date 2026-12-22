"""Tests for Evohome temperature sensors."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from evohomeasync2 import SystemMode, ZoneMode

from custom_components.evohome_gui.sensor import (
    EvohomeSystemModeSensor,
    EvohomeZoneModeSensor,
    EvohomeZonePresetSensor,
    EvohomeZoneTargetTemperatureSensor,
    EvohomeZoneTempSensor,
    async_setup_entry,
)


@pytest.mark.parametrize(
    ("temperature_status", "expected"),
    [
        ({"is_available": True, "temperature": 19.5}, 19.5),
        (None, None),
        ({"is_available": False, "temperature": 19.5}, None),
        ({}, None),
    ],
)
def test_native_value_requires_available_temperature(
    temperature_status: dict[str, bool | float] | None,
    expected: float | None,
) -> None:
    """Return a zone's temperature only when Evohome marks it available."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        temperature_status=temperature_status,
    )

    coordinator = MagicMock()
    coordinator.get_zone_temperature.return_value = (
        temperature_status.get("temperature")
        if temperature_status and temperature_status.get("is_available")
        else None
    )
    sensor = EvohomeZoneTempSensor(coordinator, zone)

    assert sensor.native_value == expected
    assert sensor.suggested_display_precision == 1
    coordinator.get_zone_temperature.assert_called_once_with(zone)


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        (SystemMode.AUTO_WITH_RESET, "AutoWithReset"),
        (SystemMode.AUTO_WITH_ECO, "Eco"),
        (SystemMode.AWAY, "Afwezig"),
        (SystemMode.DAY_OFF, "Thuis"),
        (SystemMode.CUSTOM, "Custom"),
    ],
)
def test_system_mode_sensor_maps_evohome_modes(mode: SystemMode, expected: str) -> None:
    """Expose Evohome system modes using readable labels."""
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="House"),
        mode=mode,
    )

    sensor = EvohomeSystemModeSensor(MagicMock(), system)

    assert sensor.native_value == expected


def test_zone_target_temperature_sensor_exposes_target() -> None:
    """Expose the zone's configured target temperature."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        target_heat_temperature=20.5,
    )

    sensor = EvohomeZoneTargetTemperatureSensor(MagicMock(), zone)

    assert sensor.native_value == 20.5


@pytest.mark.parametrize(
    ("target_temperature", "expected"),
    [(5, "off"), (20, "heat"), (None, "heat")],
)
def test_zone_mode_sensor_exposes_hvac_mode(
    target_temperature: float | None, expected: str
) -> None:
    """Expose the same heat/off mode as the zone climate entity."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        target_heat_temperature=target_temperature,
    )

    sensor = EvohomeZoneModeSensor(MagicMock(), zone)

    assert sensor.native_value == expected


@pytest.mark.parametrize(
    ("system_mode", "zone_mode", "expected"),
    [
        (SystemMode.AUTO, ZoneMode.FOLLOW_SCHEDULE, "none"),
        (SystemMode.AUTO, ZoneMode.TEMPORARY_OVERRIDE, "temporary"),
        (SystemMode.AUTO, ZoneMode.PERMANENT_OVERRIDE, "permanent"),
        (SystemMode.AWAY, ZoneMode.FOLLOW_SCHEDULE, "away"),
        (SystemMode.HEATING_OFF, ZoneMode.FOLLOW_SCHEDULE, None),
    ],
)
def test_zone_preset_sensor_matches_climate_preset(
    system_mode: SystemMode, zone_mode: ZoneMode, expected: str | None
) -> None:
    """Expose the effective zone preset, including inherited system presets."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        tcs=SimpleNamespace(mode=system_mode),
        mode=zone_mode,
    )

    sensor = EvohomeZonePresetSensor(MagicMock(), zone)

    assert sensor.native_value == expected


@pytest.mark.asyncio
async def test_setup_entry_creates_zone_and_system_sensors() -> None:
    """Register temperature and system mode sensors from coordinator data."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        temperature_status={"is_available": True, "temperature": 19.5},
        target_heat_temperature=20,
        min_heat_setpoint=5,
        mode=ZoneMode.FOLLOW_SCHEDULE,
        tcs=SimpleNamespace(mode=SystemMode.AUTO),
    )
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="House"),
        mode=SystemMode.AUTO_WITH_RESET,
        zones=[zone],
    )
    client = SimpleNamespace(
        locations=[SimpleNamespace(gateways=[SimpleNamespace(systems=[system])])]
    )
    coordinator = SimpleNamespace(
        data=client,
        get_zone_temperature=lambda zone: zone.temperature_status.get("temperature"),
    )
    entry = SimpleNamespace(runtime_data=coordinator)
    add_entities = MagicMock()

    await async_setup_entry(MagicMock(), entry, add_entities)

    add_entities.assert_called_once()
    (entities,), _ = add_entities.call_args
    assert len(entities) == 5
    zone_sensor = next(
        entity for entity in entities if isinstance(entity, EvohomeZoneTempSensor)
    )
    mode_sensor = next(
        entity for entity in entities if isinstance(entity, EvohomeSystemModeSensor)
    )
    assert zone_sensor.native_value == 19.5
    assert mode_sensor.native_value == "AutoWithReset"
    assert any(
        isinstance(entity, EvohomeZoneTargetTemperatureSensor) for entity in entities
    )
    assert any(isinstance(entity, EvohomeZoneModeSensor) for entity in entities)
    assert any(isinstance(entity, EvohomeZonePresetSensor) for entity in entities)
