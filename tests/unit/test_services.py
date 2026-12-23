"""Tests for Evohome integration actions."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import voluptuous as vol
from evohomeasync2 import SystemMode
from homeassistant.exceptions import HomeAssistantError

from custom_components.evohome_gui.const import DOMAIN
from custom_components.evohome_gui.services import (
    ATTR_DELAY,
    SERVICE_REFRESH_DATA,
    SERVICE_REFRESH_DATA_WITH_DELAY,
    SERVICE_REFRESH_DATA_WITH_DELAY_SCHEMA,
    SERVICE_SET_SYSTEM_MODE,
    SERVICE_SET_SYSTEM_MODE_SCHEMA,
    async_setup_services,
)


def test_set_system_mode_schema_accepts_every_enum_mode() -> None:
    """The action supports every mode in the upstream enum."""
    for mode in SystemMode:
        assert (
            SERVICE_SET_SYSTEM_MODE_SCHEMA(
                {"entity_id": "climate.house", "mode": mode.value}
            )["mode"]
            == mode.value
        )

    with pytest.raises(vol.Invalid):
        SERVICE_SET_SYSTEM_MODE_SCHEMA(
            {"entity_id": "climate.house", "mode": "not_a_mode"}
        )

    assert SERVICE_REFRESH_DATA_WITH_DELAY_SCHEMA({ATTR_DELAY: 5})[ATTR_DELAY] == 5.0
    with pytest.raises(vol.Invalid):
        SERVICE_REFRESH_DATA_WITH_DELAY_SCHEMA({ATTR_DELAY: -1})


@pytest.mark.asyncio
async def test_set_system_mode_waits_and_refreshes(monkeypatch) -> None:
    """The action waits for the mode command before refreshing immediately."""
    command = AsyncMock()
    system = SimpleNamespace(
        id="system-1",
        set_mode=AsyncMock(return_value=command),
    )
    coordinator = SimpleNamespace(
        data=SimpleNamespace(
            locations=[SimpleNamespace(gateways=[SimpleNamespace(systems=[system])])]
        ),
        async_refresh_data=AsyncMock(),
    )
    config_entry = SimpleNamespace(runtime_data=coordinator)
    entity_entry = SimpleNamespace(
        platform=DOMAIN,
        unique_id="system-1_climate",
    )
    entity_registry = MagicMock()
    entity_registry.async_get.return_value = entity_entry
    monkeypatch.setattr(
        "custom_components.evohome_gui.services.async_get_entity_registry",
        lambda hass: entity_registry,
    )
    hass = MagicMock()
    hass.config_entries.async_entries.return_value = [config_entry]
    hass.services.async_register = MagicMock()

    await async_setup_services(hass)

    handlers = {
        registration.args[1]: registration.args[2]
        for registration in hass.services.async_register.call_args_list
    }
    handler = handlers[SERVICE_SET_SYSTEM_MODE]
    await handler(
        SimpleNamespace(
            data={"entity_id": "climate.house", "mode": SystemMode.AUTO.value}
        )
    )

    system.set_mode.assert_awaited_once_with(SystemMode.AUTO)
    command.wait.assert_awaited_once()
    coordinator.async_refresh_data.assert_awaited_once()


@pytest.mark.asyncio
async def test_refresh_services_refresh_immediately_or_after_delay() -> None:
    """Refresh actions invoke the appropriate coordinator refresh method."""
    coordinator = SimpleNamespace(
        async_refresh_data=AsyncMock(),
        async_refresh_data_after_delay=AsyncMock(),
    )
    hass = MagicMock()
    hass.config_entries.async_entries.return_value = [
        SimpleNamespace(runtime_data=None),
        SimpleNamespace(runtime_data=coordinator),
    ]
    hass.services.async_register = MagicMock()

    await async_setup_services(hass)
    handlers = {
        call.args[1]: call.args[2]
        for call in hass.services.async_register.call_args_list
    }

    await handlers[SERVICE_REFRESH_DATA](SimpleNamespace(data={}))
    await handlers[SERVICE_REFRESH_DATA_WITH_DELAY](
        SimpleNamespace(data={ATTR_DELAY: 3.5})
    )

    coordinator.async_refresh_data.assert_awaited_once()
    coordinator.async_refresh_data_after_delay.assert_awaited_once_with(3.5)


@pytest.mark.asyncio
async def test_set_system_mode_rejects_non_integration_entity(monkeypatch) -> None:
    """The action refuses entity IDs that are not registered by this integration."""
    entity_registry = MagicMock()
    entity_registry.async_get.return_value = None
    monkeypatch.setattr(
        "custom_components.evohome_gui.services.async_get_entity_registry",
        lambda hass: entity_registry,
    )
    hass = MagicMock()
    hass.services.async_register = MagicMock()

    await async_setup_services(hass)
    handlers = {
        registration.args[1]: registration.args[2]
        for registration in hass.services.async_register.call_args_list
    }
    handler = handlers[SERVICE_SET_SYSTEM_MODE]

    with pytest.raises(
        HomeAssistantError, match="not an Evohome system climate entity"
    ):
        await handler(
            SimpleNamespace(
                data={"entity_id": "climate.unknown", "mode": SystemMode.AUTO.value}
            )
        )


@pytest.mark.asyncio
async def test_set_system_mode_rejects_other_platform_entity(monkeypatch) -> None:
    """The action rejects an entity registered by a different integration."""
    entity_registry = MagicMock()
    entity_registry.async_get.return_value = SimpleNamespace(platform="other")
    monkeypatch.setattr(
        "custom_components.evohome_gui.services.async_get_entity_registry",
        lambda hass: entity_registry,
    )
    hass = MagicMock()
    hass.services.async_register = MagicMock()

    await async_setup_services(hass)
    handler = {
        call.args[1]: call.args[2]
        for call in hass.services.async_register.call_args_list
    }[SERVICE_SET_SYSTEM_MODE]

    with pytest.raises(HomeAssistantError, match="not an Evohome"):
        await handler(
            SimpleNamespace(
                data={"entity_id": "climate.other", "mode": SystemMode.AUTO.value}
            )
        )


@pytest.mark.asyncio
async def test_set_system_mode_rejects_inactive_system(monkeypatch) -> None:
    """The action rejects a unique ID that no active coordinator contains."""
    entity_registry = MagicMock()
    entity_registry.async_get.return_value = SimpleNamespace(
        platform=DOMAIN,
        unique_id="missing_climate",
    )
    monkeypatch.setattr(
        "custom_components.evohome_gui.services.async_get_entity_registry",
        lambda hass: entity_registry,
    )
    system = SimpleNamespace(
        id="system-1",
        set_mode=AsyncMock(),
    )
    coordinator = SimpleNamespace(
        data=SimpleNamespace(
            locations=[SimpleNamespace(gateways=[SimpleNamespace(systems=[system])])]
        )
    )
    hass = MagicMock()
    hass.config_entries.async_entries.return_value = [
        SimpleNamespace(runtime_data=None),
        SimpleNamespace(runtime_data=coordinator),
    ]
    hass.services.async_register = MagicMock()

    await async_setup_services(hass)
    handler = {
        call.args[1]: call.args[2]
        for call in hass.services.async_register.call_args_list
    }[SERVICE_SET_SYSTEM_MODE]

    with pytest.raises(HomeAssistantError, match="not an active"):
        await handler(
            SimpleNamespace(
                data={"entity_id": "climate.missing", "mode": SystemMode.AUTO.value}
            )
        )
