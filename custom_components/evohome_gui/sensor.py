"""Sensor platform for the Evohome GUI integration."""

from __future__ import annotations

from evohomeasync2 import Zone
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EvohomeGuiConfigEntry
from .coordinator import EvohomeGuiCoordinator
from .entity import EvohomeGuiEntity, get_zones

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EvohomeGuiConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Evohome temperature sensors."""
    coordinator = entry.runtime_data
    entities = [
        EvohomeZoneTempSensor(coordinator, zone) for zone in get_zones(coordinator.data)
    ]
    async_add_entities(entities)


class EvohomeZoneTempSensor(EvohomeGuiEntity, SensorEntity):
    """Temperature sensor for an Evohome Zone."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: EvohomeGuiCoordinator, zone: Zone) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator, zone)
        self._attr_unique_id = f"{zone.id}_temperature"

    @property
    def native_value(self) -> float | None:
        """Return the current temperature."""
        if self._zone.temperature_status and self._zone.temperature_status.get(
            "is_available"
        ):
            return self._zone.temperature_status.get("temperature")
        return None
