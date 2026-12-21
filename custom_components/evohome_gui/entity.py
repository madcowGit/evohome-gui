"""Base entity for the Evohome GUI integration."""

from __future__ import annotations

from evohomeasync2 import ControlSystem, EvohomeClient, Zone
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import EvohomeGuiCoordinator


def get_zones(client: EvohomeClient) -> list[Zone]:
    """Return all heating zones across the client's locations and systems."""
    return [
        zone
        for location in client.locations
        for gateway in location.gateways
        for system in gateway.systems
        for zone in system.zones
    ]


def get_systems(client: EvohomeClient) -> list[ControlSystem]:
    """Return all temperature control systems across the client's locations."""
    return [
        system
        for location in client.locations
        for gateway in location.gateways
        for system in gateway.systems
    ]


class EvohomeGuiEntity(CoordinatorEntity[EvohomeGuiCoordinator]):
    """Base entity representing an Evohome zone."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EvohomeGuiCoordinator, zone: Zone) -> None:
        """Initialize the base entity."""
        super().__init__(coordinator)
        self._zone = zone
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(zone.id))},
            name=zone.name,
            manufacturer="Honeywell / Resideo",
            model="Evohome Zone",
        )
