"""Read-only live Evohome API checks, run only by the manual workflow."""

import os

import pytest
from evohomeasync2 import EvohomeClient
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.evohome_gui.auth import EvohomeTokenManager

pytestmark = pytest.mark.skipif(
    not os.getenv("EVOHOME_USERNAME") or not os.getenv("EVOHOME_PASSWORD"),
    reason="Set EVOHOME_USERNAME and EVOHOME_PASSWORD to run live API tests",
)


@pytest.mark.asyncio
async def test_live_account_and_location_status(hass) -> None:
    """Authenticate and read current status without changing device settings."""
    username = os.environ["EVOHOME_USERNAME"]
    password = os.environ["EVOHOME_PASSWORD"]
    token_manager = EvohomeTokenManager(
        hass,
        username,
        password,
        async_get_clientsession(hass),
    )
    client = EvohomeClient(token_manager)

    await client.setup()
    assert client.locations

    for location in client.locations:
        await location.get_status()
        assert location.status is not None
