"""Tests for Evohome temperature sensors."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from custom_components.evohome_gui.sensor import (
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


@pytest.mark.asyncio
async def test_setup_entry_creates_one_sensor_per_zone() -> None:
    """Register sensors for the zones in the coordinator's current data."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        temperature_status={"is_available": True, "temperature": 19.5},
    )
    client = SimpleNamespace(
        locations=[
            SimpleNamespace(
                gateways=[
                    SimpleNamespace(
                        systems=[SimpleNamespace(zones=[zone])]
                    )
                ]
            )
        ]
    )
    entry = SimpleNamespace(runtime_data=SimpleNamespace(data=client))
    add_entities = MagicMock()

    await async_setup_entry(MagicMock(), entry, add_entities)

    add_entities.assert_called_once()
    (entities,), _ = add_entities.call_args
    assert len(entities) == 1
    assert isinstance(entities[0], EvohomeZoneTempSensor)
    assert entities[0].native_value == 19.5
