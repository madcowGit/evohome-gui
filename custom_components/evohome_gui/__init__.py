"""The Evohome GUI integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import EvohomeGuiCoordinator
from .services import async_setup_services

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.CLIMATE, Platform.SENSOR]

type EvohomeGuiConfigEntry = ConfigEntry[EvohomeGuiCoordinator]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up integration services."""
    await async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: EvohomeGuiConfigEntry) -> bool:
    """Set up Evohome GUI from a config entry."""
    coordinator = EvohomeGuiCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: EvohomeGuiConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_reload_entry(hass: HomeAssistant, entry: EvohomeGuiConfigEntry) -> None:
    """Reload config entry when options are updated via GUI."""
    await hass.config_entries.async_reload(entry.entry_id)
