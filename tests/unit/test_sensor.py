"""Tests for Evohome temperature sensors."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from evohomeasync2 import SystemMode

from custom_components.evohome_gui.sensor import (
    EvohomeSystemModeSensor,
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

    sensor = EvohomeZoneTempSensor(MagicMock(), zone)

    assert sensor.native_value == expected
    assert sensor.suggested_display_precision == 1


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


@pytest.mark.asyncio
async def test_setup_entry_creates_zone_and_system_sensors() -> None:
    """Register temperature and system mode sensors from coordinator data."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        temperature_status={"is_available": True, "temperature": 19.5},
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
    entry = SimpleNamespace(runtime_data=SimpleNamespace(data=client))
    add_entities = MagicMock()

    await async_setup_entry(MagicMock(), entry, add_entities)

    add_entities.assert_called_once()
    (entities,), _ = add_entities.call_args
    assert len(entities) == 2
    zone_sensor = next(
        entity for entity in entities if isinstance(entity, EvohomeZoneTempSensor)
    )
    mode_sensor = next(
        entity for entity in entities if isinstance(entity, EvohomeSystemModeSensor)
    )
    assert zone_sensor.native_value == 19.5
    assert mode_sensor.native_value == "AutoWithReset"
