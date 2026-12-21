"""Climate platform for the Evohome GUI integration."""

from __future__ import annotations

from typing import Any

from evohomeasync2 import Zone
from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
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
    """Set up Evohome climate zones."""
    coordinator = entry.runtime_data
    entities = [
        EvohomeZoneClimate(coordinator, zone) for zone in get_zones(coordinator.data)
    ]
    async_add_entities(entities)


class EvohomeZoneClimate(EvohomeGuiEntity, ClimateEntity):
    """Representation of an Evohome Zone."""

    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
    )

    def __init__(self, coordinator: EvohomeGuiCoordinator, zone: Zone) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator, zone)
        self._attr_unique_id = f"{zone.id}_climate"
        self._attr_min_temp = zone.min_heat_setpoint
        self._attr_max_temp = zone.max_heat_setpoint

    @property
    def current_temperature(self) -> float | None:
        """Return the current temperature."""
        return self._zone.temperature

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

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature."""
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is not None:
            command = await self._zone.set_temperature(temp)
            await command.wait()
            await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Turn a zone off at its minimum setpoint or resume its schedule."""
        if hvac_mode == HVACMode.OFF:
            command = await self._zone.set_temperature(self._zone.min_heat_setpoint)
        elif hvac_mode == HVACMode.HEAT:
            command = await self._zone.reset()
        else:
            raise HomeAssistantError(f"Unsupported Evohome HVAC mode: {hvac_mode}")

        await command.wait()
        await self.coordinator.async_request_refresh()
