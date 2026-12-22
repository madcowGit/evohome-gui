"""DataUpdateCoordinator for the Evohome GUI integration."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from evohomeasync import EvohomeClient as LegacyEvohomeClient
from evohomeasync2 import EvohomeClient, Zone
from evohomeasync2.exceptions import BadUserCredentialsError, EvohomeError
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .auth import EvohomeTokenManager
from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class EvohomeGuiCoordinator(DataUpdateCoordinator[EvohomeClient]):
    """Coordinator to manage fetching Evohome data from the API."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        self.config_entry = entry

        username = entry.options.get(CONF_USERNAME, entry.data[CONF_USERNAME])
        password = entry.options.get(CONF_PASSWORD, entry.data[CONF_PASSWORD])
        scan_interval = entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )

        token_manager = EvohomeTokenManager(
            hass, username, password, async_get_clientsession(hass)
        )
        self.client = EvohomeClient(token_manager)
        self.temperature_client = LegacyEvohomeClient(token_manager)
        self.precise_temperatures: dict[str, float | None] = {}

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )

    async def _async_update_data(self) -> EvohomeClient:
        """Fetch data from the Evohome API."""
        try:
            await self.client.setup()
            for location in self.client.locations:
                await location.get_status()
        except BadUserCredentialsError as err:
            raise ConfigEntryAuthFailed("Evohome credentials are invalid") from err
        except EvohomeError as err:
            raise UpdateFailed(f"Error communicating with Evohome API: {err}") from err

        temperatures: dict[str, float | None] = {}
        try:
            await self.temperature_client.get_status()
            for location in self.temperature_client.locations:
                if tcs := location.tcs:
                    temperatures.update(
                        await tcs.get_temperatures(dont_update_status=True)
                    )
        except BadUserCredentialsError as err:
            raise ConfigEntryAuthFailed("Evohome credentials are invalid") from err
        except EvohomeError as err:
            _LOGGER.warning(
                "Unable to retrieve higher-precision temperatures; "
                "using standard readings: %s",
                err,
            )
            temperatures.clear()

        self.precise_temperatures = temperatures
        return self.client

    def get_zone_temperature(self, zone: Zone) -> float | None:
        """Return the legacy API's higher-precision reading when available."""
        if zone.id in self.precise_temperatures:
            return self.precise_temperatures[zone.id]
        return zone.temperature

    async def async_refresh_data(self) -> None:
        """Refresh Evohome data immediately."""
        await self.async_request_refresh()

    async def async_refresh_data_after_delay(self, delay: float) -> None:
        """Refresh Evohome data after the requested delay in seconds."""
        await asyncio.sleep(delay)
        await self.async_refresh_data()
