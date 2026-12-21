"""Actions for the Evohome GUI integration."""

from __future__ import annotations

import voluptuous as vol
from evohomeasync2 import SystemMode
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity_registry import async_get as async_get_entity_registry

from .const import DOMAIN
from .entity import get_systems

SERVICE_SET_SYSTEM_MODE = "set_system_mode"
ATTR_ENTITY_ID = "entity_id"
ATTR_MODE = "mode"

SERVICE_SET_SYSTEM_MODE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_id,
        vol.Required(ATTR_MODE): vol.In([mode.value for mode in SystemMode]),
    }
)


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register Evohome actions."""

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
                await coordinator.async_request_refresh()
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
