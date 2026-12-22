"""Climate platform for the Evohome GUI integration."""

from __future__ import annotations

from typing import Any

from evohomeasync2 import SystemMode, Zone, ZoneMode
from homeassistant.components.climate import (
    PRESET_AWAY,
    PRESET_ECO,
    PRESET_HOME,
    PRESET_NONE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import (
    ATTR_TEMPERATURE,
    PRECISION_TENTHS,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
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
    """Set up Evohome climate zones."""
    coordinator = entry.runtime_data
    entities = [
        EvohomeZoneClimate(coordinator, zone) for zone in get_zones(coordinator.data)
    ]
    entities.extend(
        EvohomeSystemClimate(coordinator, system)
        for system in get_systems(coordinator.data)
    )
    async_add_entities(entities)


PRESET_CUSTOM = "Custom"

SYSTEM_PRESETS = {
    SystemMode.AWAY: PRESET_AWAY,
    SystemMode.AUTO_WITH_ECO: PRESET_ECO,
    SystemMode.DAY_OFF: PRESET_HOME,
    SystemMode.CUSTOM: PRESET_CUSTOM,
}
HA_PRESET_TO_SYSTEM = {preset: mode for mode, preset in SYSTEM_PRESETS.items()}

ZONE_PRESETS = {
    ZoneMode.FOLLOW_SCHEDULE: PRESET_NONE,
    ZoneMode.TEMPORARY_OVERRIDE: "temporary",
    ZoneMode.PERMANENT_OVERRIDE: "permanent",
}
HA_PRESET_TO_ZONE = {preset: mode for mode, preset in ZONE_PRESETS.items()}


class EvohomeSystemClimate(CoordinatorEntity[EvohomeGuiCoordinator], ClimateEntity):
    """Representation of an Evohome temperature control system."""

    _attr_precision = PRECISION_TENTHS
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]

    def __init__(self, coordinator: EvohomeGuiCoordinator, system: Any) -> None:
        """Initialize the system climate entity."""
        super().__init__(coordinator)
        self._system = system
        self._attr_has_entity_name = True
        self._attr_name = system.location.name
        self._attr_unique_id = f"{system.id}_climate"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(system.id))},
            name=system.location.name,
            manufacturer="Honeywell / Resideo",
            model="Evohome Controller",
        )
        self._attr_preset_modes = [
            SYSTEM_PRESETS[mode]
            for mode in system.allowed_modes
            if mode in SYSTEM_PRESETS
        ]
        self._attr_supported_features = (
            ClimateEntityFeature.PRESET_MODE
            | ClimateEntityFeature.TURN_OFF
            | ClimateEntityFeature.TURN_ON
        )

    @property
    def current_temperature(self) -> float | None:
        """Return the average current temperature of the system's zones."""
        temperatures: list[float] = []
        for zone in self._system.zones:
            if (temperature := self.coordinator.get_zone_temperature(zone)) is not None:
                temperatures.append(temperature)
        return (
            round(sum(temperatures) / len(temperatures), 1) if temperatures else None
        )

    @property
    def hvac_mode(self) -> HVACMode:
        """Return the system's HVAC mode."""
        return (
            HVACMode.OFF
            if self._system.mode in (SystemMode.HEATING_OFF, SystemMode.OFF)
            else HVACMode.HEAT
        )

    @property
    def preset_mode(self) -> str | None:
        """Return the system's current preset."""
        return SYSTEM_PRESETS.get(self._system.mode)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set the system to heating or heating off."""
        if hvac_mode == HVACMode.OFF:
            command = await self._system.set_heatingoff()
        elif hvac_mode == HVACMode.HEAT:
            command = await self._system.set_auto()
        else:
            raise HomeAssistantError(f"Unsupported Evohome HVAC mode: {hvac_mode}")

        await command.wait()
        await self.coordinator.async_refresh_data()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set the system operating mode."""
        system_mode = HA_PRESET_TO_SYSTEM.get(preset_mode, SystemMode.AUTO)
        command = await self._system.set_mode(system_mode)
        await command.wait()
        await self.coordinator.async_refresh_data()


class EvohomeZoneClimate(EvohomeGuiEntity, ClimateEntity):
    """Representation of an Evohome Zone."""

    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
    )
    _attr_precision = PRECISION_TENTHS

    def __init__(self, coordinator: EvohomeGuiCoordinator, zone: Zone) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator, zone)
        self._attr_unique_id = f"{zone.id}_climate"
        self._attr_min_temp = zone.min_heat_setpoint
        self._attr_max_temp = zone.max_heat_setpoint
        self._attr_target_temperature_step = zone.setpoint_capabilities[
            "value_resolution"
        ]
        self._attr_preset_modes = list(HA_PRESET_TO_ZONE)

    @property
    def current_temperature(self) -> float | None:
        """Return the current temperature."""
        return self.coordinator.get_zone_temperature(self._zone)

    @property
    def target_temperature(self) -> float | None:
        """Return the target temperature."""
        return self._zone.target_heat_temperature

    @property
    def hvac_mode(self) -> HVACMode:
        """Return current HVAC mode."""
        return (
            HVACMode.OFF
            if self.target_temperature is not None
            and self.target_temperature <= self._zone.min_heat_setpoint
            else HVACMode.HEAT
        )

    @property
    def preset_mode(self) -> str | None:
        """Return the zone setpoint mode or inherited system preset."""
        if self._zone.tcs.mode in (SystemMode.AWAY, SystemMode.HEATING_OFF):
            return SYSTEM_PRESETS.get(self._zone.tcs.mode)
        return ZONE_PRESETS.get(self._zone.mode)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set FollowSchedule, TemporaryOverride, or PermanentOverride."""
        zone_mode = HA_PRESET_TO_ZONE.get(preset_mode)
        temperature = self._zone.target_heat_temperature
        if temperature is None:
            raise HomeAssistantError("Evohome zone has no target temperature")
        if zone_mode == ZoneMode.FOLLOW_SCHEDULE or zone_mode is None:
            command = await self._zone.reset()
        elif zone_mode == ZoneMode.TEMPORARY_OVERRIDE:
            until = getattr(self._zone, "next_switchpoint", None)
            command = await self._zone.set_temperature(
                temperature,
                until=until,
            )
        else:
            command = await self._zone.set_temperature(temperature)

        await command.wait()
        await self.coordinator.async_refresh_data()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature."""
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is not None:
            if getattr(self._zone, "mode", None) == ZoneMode.TEMPORARY_OVERRIDE:
                command = await self._zone.set_temperature(
                    temp,
                    until=getattr(self._zone, "until", None),
                )
            else:
                command = await self._zone.set_temperature(temp)
            await command.wait()
            await self.coordinator.async_refresh_data()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Turn a zone off at its minimum setpoint or resume its schedule."""
        if hvac_mode == HVACMode.OFF:
            command = await self._zone.set_temperature(self._zone.min_heat_setpoint)
        elif hvac_mode == HVACMode.HEAT:
            command = await self._zone.reset()
        else:
            raise HomeAssistantError(f"Unsupported Evohome HVAC mode: {hvac_mode}")

        await command.wait()
        await self.coordinator.async_refresh_data()
