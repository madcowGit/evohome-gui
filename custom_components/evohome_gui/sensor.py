"""Sensor platform for the Evohome GUI integration."""

from __future__ import annotations

from evohomeasync2 import ControlSystem, SystemMode, Zone, ZoneMode
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EvohomeGuiConfigEntry
from .const import DOMAIN
from .coordinator import EvohomeGuiCoordinator
from .entity import EvohomeGuiEntity, get_systems, get_zones

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EvohomeGuiConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Evohome temperature sensors."""
    coordinator = entry.runtime_data
    zones = get_zones(coordinator.data)
    entities = [EvohomeZoneTempSensor(coordinator, zone) for zone in zones]
    for zone in zones:
        entities.extend(
            (
                EvohomeZoneTargetTemperatureSensor(coordinator, zone),
                EvohomeZoneModeSensor(coordinator, zone),
                EvohomeZonePresetSensor(coordinator, zone),
            )
        )
    entities.extend(
        EvohomeSystemModeSensor(coordinator, system)
        for system in get_systems(coordinator.data)
    )
    async_add_entities(entities)


SYSTEM_MODE_NAMES = {
    SystemMode.AUTO: "Auto",
    SystemMode.AUTO_WITH_RESET: "AutoWithReset",
    SystemMode.AUTO_WITH_ECO: "Eco",
    SystemMode.AWAY: "Afwezig",
    SystemMode.DAY_OFF: "Thuis",
    SystemMode.CUSTOM: "Custom",
    SystemMode.HEATING_OFF: "HeatingOff",
    SystemMode.OFF: "Off",
    SystemMode.HEAT: "Heat",
    SystemMode.COOL: "Cool",
}

ZONE_PRESET_NAMES = {
    ZoneMode.FOLLOW_SCHEDULE: "none",
    ZoneMode.TEMPORARY_OVERRIDE: "temporary",
    ZoneMode.PERMANENT_OVERRIDE: "permanent",
}


class EvohomeSystemModeSensor(CoordinatorEntity[EvohomeGuiCoordinator], SensorEntity):
    """Sensor for an Evohome system's operating mode."""

    _attr_has_entity_name = True
    _attr_name = "System mode"

    def __init__(
        self, coordinator: EvohomeGuiCoordinator, system: ControlSystem
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._system = system
        self._attr_unique_id = f"{system.id}_system_mode"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(system.id))},
            name=system.location.name,
            manufacturer="Honeywell / Resideo",
            model="Evohome Controller",
        )

    @property
    def native_value(self) -> str:
        """Return the current system mode."""
        return SYSTEM_MODE_NAMES[self._system.mode]


class EvohomeZoneTempSensor(EvohomeGuiEntity, SensorEntity):
    """Temperature sensor for an Evohome Zone."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1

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


class EvohomeZoneTargetTemperatureSensor(EvohomeGuiEntity, SensorEntity):
    """Target temperature sensor for an Evohome zone."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_suggested_display_precision = 1
    _attr_name = "Target temperature"

    def __init__(self, coordinator: EvohomeGuiCoordinator, zone: Zone) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator, zone)
        self._attr_unique_id = f"{zone.id}_target_temperature"

    @property
    def native_value(self) -> float | None:
        """Return the current target temperature."""
        return self._zone.target_heat_temperature


class EvohomeZoneModeSensor(EvohomeGuiEntity, SensorEntity):
    """HVAC mode sensor for an Evohome zone."""

    _attr_name = "Mode"

    def __init__(self, coordinator: EvohomeGuiCoordinator, zone: Zone) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator, zone)
        self._attr_unique_id = f"{zone.id}_mode"

    @property
    def native_value(self) -> str:
        """Return the zone's current HVAC mode."""
        target_temperature = self._zone.target_heat_temperature
        if (
            target_temperature is not None
            and target_temperature <= self._zone.min_heat_setpoint
        ):
            return "off"
        return "heat"


class EvohomeZonePresetSensor(EvohomeGuiEntity, SensorEntity):
    """Preset sensor for an Evohome zone."""

    _attr_name = "Preset"

    def __init__(self, coordinator: EvohomeGuiCoordinator, zone: Zone) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator, zone)
        self._attr_unique_id = f"{zone.id}_preset"

    @property
    def native_value(self) -> str | None:
        """Return the current zone preset."""
        if self._zone.tcs.mode in (SystemMode.AWAY, SystemMode.HEATING_OFF):
            return {
                SystemMode.AWAY: "away",
                SystemMode.HEATING_OFF: None,
            }[self._zone.tcs.mode]
        return ZONE_PRESET_NAMES.get(self._zone.mode)
