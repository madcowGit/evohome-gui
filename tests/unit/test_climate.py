"""Tests for Evohome climate behavior."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.components.climate import HVACMode
from homeassistant.const import ATTR_TEMPERATURE

from custom_components.evohome_gui.climate import EvohomeZoneClimate


@pytest.mark.asyncio
async def test_set_temperature_waits_for_command_and_refreshes() -> None:
    """Wait for Evohome to confirm a setpoint before refreshing state."""
    command = AsyncMock()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        set_temperature=AsyncMock(return_value=command),
    )
    coordinator = MagicMock()
    coordinator.async_request_refresh = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    await entity.async_set_temperature(**{ATTR_TEMPERATURE: 20})

    command.wait.assert_awaited_once()
    coordinator.async_request_refresh.assert_awaited_once()


@pytest.mark.asyncio
async def test_turning_zone_off_uses_minimum_setpoint() -> None:
    """A zone off command sets its minimum; on resumes its schedule."""
    off_command = AsyncMock()
    on_command = AsyncMock()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        min_heat_setpoint=5,
        max_heat_setpoint=35,
        set_temperature=AsyncMock(return_value=off_command),
        reset=AsyncMock(return_value=on_command),
    )
    coordinator = MagicMock()
    coordinator.async_request_refresh = AsyncMock()
    entity = EvohomeZoneClimate(coordinator, zone)

    await entity.async_set_hvac_mode(HVACMode.OFF)
    zone.set_temperature.assert_awaited_once_with(5)
    off_command.wait.assert_awaited_once()

    await entity.async_set_hvac_mode(HVACMode.HEAT)
    zone.reset.assert_awaited_once()
    on_command.wait.assert_awaited_once()
    assert coordinator.async_request_refresh.await_count == 2
