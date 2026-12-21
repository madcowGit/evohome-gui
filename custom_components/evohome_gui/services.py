"""Actions for the Evohome GUI integration."""

from __future__ import annotations

import voluptuous as vol
from evohomeasync2 import SystemMode
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity_registry import async_get as async_get_entity_registry

from .const import ACTION_REFRESH_DELAY, DOMAIN
from .entity import get_systems

SERVICE_SET_SYSTEM_MODE = "set_system_mode"
SERVICE_REFRESH_DATA = "refresh_data"
SERVICE_REFRESH_DATA_WITH_DELAY = "refresh_data_with_delay"
ATTR_ENTITY_ID = "entity_id"
ATTR_MODE = "mode"
ATTR_DELAY = "delay"

SERVICE_SET_SYSTEM_MODE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_id,
        vol.Required(ATTR_MODE): vol.In([mode.value for mode in SystemMode]),
    }
)
SERVICE_REFRESH_DATA_WITH_DELAY_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DELAY): vol.All(vol.Coerce(float), vol.Range(min=0)),
    }
)


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register Evohome actions."""

    def get_coordinators():
        """Return the active Evohome coordinators."""
        return [
            coordinator
            for config_entry in hass.config_entries.async_entries(DOMAIN)
            if (coordinator := getattr(config_entry, "runtime_data", None)) is not None
        ]

    async def async_refresh_data(call: ServiceCall) -> None:
        """Immediately refresh data for all active Evohome systems."""
        for coordinator in get_coordinators():
            await coordinator.async_refresh_data()

    async def async_refresh_data_with_delay(call: ServiceCall) -> None:
        """Refresh data for all active Evohome systems after a delay."""
        for coordinator in get_coordinators():
            await coordinator.async_refresh_data_after_delay(call.data[ATTR_DELAY])

    async def async_set_system_mode(call: ServiceCall) -> None:
        """Set the operating mode for an Evohome system."""
        entity_id = call.data[ATTR_ENTITY_ID]
        entity_entry = async_get_entity_registry(hass).async_get(entity_id)
        if entity_entry is None or entity_entry.platform != DOMAIN:
            raise HomeAssistantError(
                f"{entity_id} is not an Evohome system climate entity"
            )

        for config_entry in hass.config_entries.async_entries(DOMAIN):
            coordinator = getattr(config_entry, "runtime_data", None)
            if coordinator is None:
                continue
            for system in get_systems(coordinator.data):
                if entity_entry.unique_id != f"{system.id}_climate":
                    continue
                command = await system.set_mode(SystemMode(call.data[ATTR_MODE]))
                await command.wait()
                await coordinator.async_refresh_data_after_delay(
                    ACTION_REFRESH_DELAY
                )
                return

        raise HomeAssistantError(
            f"{entity_id} is not an active Evohome system climate entity"
        )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_SYSTEM_MODE,
        async_set_system_mode,
        schema=SERVICE_SET_SYSTEM_MODE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH_DATA,
        async_refresh_data,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH_DATA_WITH_DELAY,
        async_refresh_data_with_delay,
        schema=SERVICE_REFRESH_DATA_WITH_DELAY_SCHEMA,
    )
