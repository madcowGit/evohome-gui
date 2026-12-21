"""Button platform for the Evohome GUI integration."""

from __future__ import annotations

from evohomeasync2 import CommTask, ControlSystem, Zone
from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EvohomeGuiConfigEntry
from .const import ACTION_REFRESH_DELAY, DOMAIN
from .coordinator import EvohomeGuiCoordinator
from .entity import (
    get_systems,
    get_zones,
)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EvohomeGuiConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Evohome reset buttons."""
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = [
        EvohomeSystemResetButton(coordinator, system)
        for system in get_systems(coordinator.data)
    ]
    entities.extend(
        EvohomeSystemZonesResetButton(coordinator, system)
        for system in get_systems(coordinator.data)
    )
    entities.extend(
        EvohomeZoneResetButton(coordinator, zone)
        for zone in get_zones(coordinator.data)
    )
    async_add_entities(entities)


class EvohomeResetButton(CoordinatorEntity[EvohomeGuiCoordinator], ButtonEntity):
    """Base class for Evohome reset buttons."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: EvohomeGuiCoordinator) -> None:
        """Initialize the reset button."""
        super().__init__(coordinator)

    async def async_press(self) -> None:
        """Reset the Evohome entity to its base mode."""
        result = await self._async_reset()
        tasks = result if isinstance(result, list) else [result]
        for task in tasks:
            await task.wait()
        await self.coordinator.async_refresh_data_after_delay(ACTION_REFRESH_DELAY)

    async def _async_reset(self) -> CommTask | list[CommTask]:
        """Return the command or commands needed to reset this entity."""
        return await self._device.reset()


class EvohomeSystemResetButton(EvohomeResetButton):
    """Reset an Evohome system to Auto and reset all overrides."""

    _attr_name = "Reset system mode"

    def __init__(
        self,
        coordinator: EvohomeGuiCoordinator,
        system: ControlSystem,
    ) -> None:
        """Initialize the system reset button."""
        super().__init__(coordinator)
        self._device = system
        self._attr_unique_id = f"{system.id}_reset"

    async def _async_reset(self) -> list[CommTask]:
        """Set the system to Auto and reset zones and hot water schedules."""
        tasks = [await self._device.set_auto()]
        tasks.extend([await zone.reset() for zone in self._device.zones])
        if self._device.hotwater:
            tasks.append(await self._device.hotwater.reset())
        return tasks


class EvohomeSystemZonesResetButton(EvohomeResetButton):
    """Reset all Evohome zones in a system to follow their schedules."""

    _attr_has_entity_name = True
    _attr_name = "Reset all zones"

    def __init__(
        self,
        coordinator: EvohomeGuiCoordinator,
        system: ControlSystem,
    ) -> None:
        """Initialize the system zones reset button."""
        super().__init__(coordinator)
        self._device = system
        self._attr_unique_id = f"{system.id}_zones_reset"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(system.id))},
            name=system.location.name,
            manufacturer="Honeywell / Resideo",
            model="Evohome Controller",
        )

    async def _async_reset(self) -> list[CommTask]:
        """Set all zones in the system to follow their schedules."""
        return [await zone.reset() for zone in self._device.zones]


class EvohomeZoneResetButton(EvohomeResetButton):
    """Clear an Evohome zone override."""

    _attr_has_entity_name = True
    _attr_name = "Reset zone"

    def __init__(
        self,
        coordinator: EvohomeGuiCoordinator,
        zone: Zone,
    ) -> None:
        """Initialize the zone reset button."""
        super().__init__(coordinator)
        self._device = zone
        self._attr_unique_id = f"{zone.id}_reset"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(zone.id))},
            name=zone.name,
            manufacturer="Honeywell / Resideo",
            model="Evohome Zone",
        )
