"""Tests for coordinator refresh behavior."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from evohomeasync2.exceptions import BadUserCredentialsError, EvohomeError
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.evohome_gui.coordinator import EvohomeGuiCoordinator


@pytest.mark.asyncio
async def test_refresh_sets_up_client_and_updates_each_location() -> None:
    """Refresh location status after loading the account configuration."""
    locations = [SimpleNamespace(get_status=AsyncMock()) for _ in range(2)]
    client = SimpleNamespace(setup=AsyncMock(), locations=locations)
    legacy_tcs = SimpleNamespace(
        get_temperatures=AsyncMock(return_value={"zone-1": 19.7})
    )
    legacy_client = SimpleNamespace(
        get_status=AsyncMock(),
        locations=[SimpleNamespace(tcs=legacy_tcs)],
    )
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.client = client
    coordinator.temperature_client = legacy_client
    coordinator.precise_temperatures = {}

    assert await coordinator._async_update_data() is client

    client.setup.assert_awaited_once()
    for location in locations:
        location.get_status.assert_awaited_once()
    legacy_client.get_status.assert_awaited_once()
    legacy_tcs.get_temperatures.assert_awaited_once_with(dont_update_status=True)
    assert coordinator.precise_temperatures == {"zone-1": 19.7}


def test_zone_temperature_prefers_legacy_precision() -> None:
    """Use the precise reading when the old API has one for the zone."""
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.precise_temperatures = {"zone-1": 19.7}
    zone = SimpleNamespace(id="zone-1", temperature=20.0)

    assert coordinator.get_zone_temperature(zone) == 19.7


def test_zone_temperature_preserves_unavailable_legacy_reading() -> None:
    """Do not fall back to rounded data when the legacy API reports unavailable."""
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.precise_temperatures = {"zone-1": None}
    zone = SimpleNamespace(id="zone-1", temperature=20.0)

    assert coordinator.get_zone_temperature(zone) is None


@pytest.mark.asyncio
async def test_refresh_falls_back_when_legacy_api_fails(caplog) -> None:
    """Keep normal API readings available when high-precision polling fails."""
    client = SimpleNamespace(setup=AsyncMock(), locations=[])
    legacy_client = SimpleNamespace(
        get_status=AsyncMock(side_effect=EvohomeError("legacy API unavailable"))
    )
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.client = client
    coordinator.temperature_client = legacy_client
    coordinator.precise_temperatures = {"stale-zone": 19.7}

    assert await coordinator._async_update_data() is client

    assert coordinator.precise_temperatures == {}
    assert "using standard readings" in caplog.text


@pytest.mark.asyncio
async def test_refresh_data_after_delay_waits_before_refresh(monkeypatch) -> None:
    """Immediate and delayed refresh methods request coordinator updates."""
    sleep = AsyncMock()
    monkeypatch.setattr(
        "custom_components.evohome_gui.coordinator.asyncio.sleep",
        sleep,
    )
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.async_request_refresh = AsyncMock()

    await coordinator.async_refresh_data()
    sleep.assert_not_awaited()
    await coordinator.async_refresh_data_after_delay(7)

    sleep.assert_awaited_once_with(7)
    assert coordinator.async_request_refresh.await_count == 2


def test_zone_temperature_falls_back_to_rounded_reading() -> None:
    """Use the standard zone temperature when no legacy reading exists."""
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.precise_temperatures = {}
    zone = SimpleNamespace(id="zone-1", temperature=20.0)

    assert coordinator.get_zone_temperature(zone) == 20.0


@pytest.mark.asyncio
async def test_refresh_reports_primary_api_authentication_failure() -> None:
    """Convert primary API credential failures to config-entry auth failures."""
    client = SimpleNamespace(
        setup=AsyncMock(
            side_effect=BadUserCredentialsError("invalid credentials")
        ),
        locations=[],
    )
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.client = client
    coordinator.temperature_client = SimpleNamespace()
    coordinator.precise_temperatures = {}

    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


@pytest.mark.asyncio
async def test_refresh_reports_primary_api_communication_failure() -> None:
    """Convert primary API transport failures to update failures."""
    client = SimpleNamespace(
        setup=AsyncMock(side_effect=EvohomeError("API unavailable")),
        locations=[],
    )
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.client = client
    coordinator.temperature_client = SimpleNamespace()
    coordinator.precise_temperatures = {}

    with pytest.raises(UpdateFailed, match="Error communicating"):
        await coordinator._async_update_data()


@pytest.mark.asyncio
async def test_refresh_reports_legacy_api_authentication_failure() -> None:
    """Convert legacy API credential failures even while primary data succeeds."""
    client = SimpleNamespace(setup=AsyncMock(), locations=[])
    legacy_client = SimpleNamespace(
        get_status=AsyncMock(
            side_effect=BadUserCredentialsError("invalid legacy credentials")
        )
    )
    coordinator = object.__new__(EvohomeGuiCoordinator)
    coordinator.client = client
    coordinator.temperature_client = legacy_client
    coordinator.precise_temperatures = {}

    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()
