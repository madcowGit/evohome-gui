"""Tests for the Evohome config and options flows."""

from unittest.mock import AsyncMock, patch

import pytest
from evohomeasync2.exceptions import BadUserCredentialsError, EvohomeError
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.evohome_gui.config_flow import validate_input
from custom_components.evohome_gui.const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

USER_INPUT = {
    "username": "user@example.com",
    "password": "secret",
    CONF_SCAN_INTERVAL: 120,
}


async def start_user_flow(hass):
    """Start and display the user config flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    return result


async def configure_user_flow(hass, result, user_input=USER_INPUT):
    """Submit user input to the active flow."""
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_user_flow_creates_entry_and_stores_interval(hass) -> None:
    """Valid credentials create an entry and store interval as an option."""
    with patch(
        "custom_components.evohome_gui.config_flow.validate_input",
        new_callable=AsyncMock,
    ) as validate:
        result = await configure_user_flow(hass, await start_user_flow(hass))

    validate.assert_awaited_once()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == USER_INPUT["username"]
    assert result["data"] == {
        "username": USER_INPUT["username"],
        "password": USER_INPUT["password"],
    }
    assert result["options"] == {CONF_SCAN_INTERVAL: 120}
    assert result["result"].unique_id == USER_INPUT["username"]


async def test_user_flow_uses_default_poll_interval(hass) -> None:
    """The form schema supplies the default poll interval."""
    with patch(
        "custom_components.evohome_gui.config_flow.validate_input",
        new_callable=AsyncMock,
    ):
        result = await configure_user_flow(
            hass,
            await start_user_flow(hass),
            {"username": "user@example.com", "password": "secret"},
        )

    assert result["options"] == {CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL}


async def test_user_flow_aborts_duplicate_account(hass) -> None:
    """An existing account cannot be configured a second time."""
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    MockConfigEntry(
        domain=DOMAIN,
        data={"username": USER_INPUT["username"], "password": "old"},
        unique_id=USER_INPUT["username"],
    ).add_to_hass(hass)

    with patch(
        "custom_components.evohome_gui.config_flow.validate_input",
        new_callable=AsyncMock,
    ):
        result = await configure_user_flow(hass, await start_user_flow(hass))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("exception", "error"),
    [
        (BadUserCredentialsError("invalid"), "invalid_auth"),
        (EvohomeError("offline"), "cannot_connect"),
        (RuntimeError("unexpected"), "unknown"),
    ],
)
async def test_user_flow_displays_validation_errors(hass, exception, error) -> None:
    """Authentication, connectivity, and unexpected failures keep the form open."""
    with patch(
        "custom_components.evohome_gui.config_flow.validate_input",
        new_callable=AsyncMock,
        side_effect=exception,
    ):
        result = await configure_user_flow(hass, await start_user_flow(hass))

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


@pytest.mark.parametrize(
    ("data", "options", "expected_interval"),
    [
        (
            {"username": USER_INPUT["username"], "password": "secret"},
            {CONF_SCAN_INTERVAL: 120},
            120,
        ),
        (
            {
                "username": USER_INPUT["username"],
                "password": "secret",
                CONF_SCAN_INTERVAL: 180,
            },
            {},
            180,
        ),
        (
            {"username": USER_INPUT["username"], "password": "secret"},
            {},
            DEFAULT_SCAN_INTERVAL,
        ),
    ],
)
async def test_options_flow_defaults_and_saves_interval(
    hass, data, options, expected_interval
) -> None:
    """The options form uses the saved interval or falls back to its default."""
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(
        domain=DOMAIN,
        data=data,
        options=options,
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["data_schema"]({}) == {CONF_SCAN_INTERVAL: expected_interval}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={CONF_SCAN_INTERVAL: 300}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_SCAN_INTERVAL: 300}


async def test_validate_input_sets_up_evohome_client(hass) -> None:
    """Input validation constructs a client using HA's shared web session."""
    client = AsyncMock()

    with (
        patch(
            "custom_components.evohome_gui.config_flow.EvohomeTokenManager"
        ) as token_manager,
        patch(
            "custom_components.evohome_gui.config_flow.EvohomeClient",
            return_value=client,
        ),
        patch(
            "custom_components.evohome_gui.config_flow.async_get_clientsession",
            return_value="websession",
        ),
    ):
        await validate_input(
            hass, {"username": "user@example.com", "password": "secret"}
        )

    token_manager.assert_called_once_with(
        hass, "user@example.com", "secret", "websession"
    )
    client.setup.assert_awaited_once()


@pytest.mark.parametrize(
    ("exception", "error"),
    [
        (BadUserCredentialsError("invalid"), "invalid_auth"),
        (EvohomeError("offline"), "cannot_connect"),
        (RuntimeError("unexpected"), "unknown"),
    ],
)
async def test_reauth_flow_displays_validation_errors(hass, exception, error) -> None:
    """Reauthentication maps auth, connection, and unexpected failures."""
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"username": USER_INPUT["username"], "password": "old"},
        unique_id=USER_INPUT["username"],
    )
    entry.add_to_hass(hass)

    entry.async_start_reauth(hass)
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["step_id"] == "reauth_confirm"

    with patch(
        "custom_components.evohome_gui.config_flow.validate_input",
        new_callable=AsyncMock,
        side_effect=exception,
    ):
        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"], user_input={"password": "new"}
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


async def test_reauth_flow_updates_credentials(hass) -> None:
    """Successful reauthentication updates stored credentials and reloads entry."""
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"username": USER_INPUT["username"], "password": "old"},
        unique_id=USER_INPUT["username"],
    )
    entry.add_to_hass(hass)

    entry.async_start_reauth(hass)
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()

    with patch(
        "custom_components.evohome_gui.config_flow.validate_input",
        new_callable=AsyncMock,
    ) as validate:
        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"], user_input={"password": "new"}
        )

    validate.assert_awaited_once_with(
        hass, {"username": USER_INPUT["username"], "password": "new"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["password"] == "new"
