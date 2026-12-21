"""Tests for Evohome integration actions."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import voluptuous as vol
from evohomeasync2 import SystemMode
from homeassistant.exceptions import HomeAssistantError

from custom_components.evohome_gui.const import DOMAIN
from custom_components.evohome_gui.services import (
    SERVICE_SET_SYSTEM_MODE,
    SERVICE_SET_SYSTEM_MODE_SCHEMA,
    async_setup_services,
)


def test_set_system_mode_schema_accepts_every_enum_mode() -> None:
    """The action supports every mode in the upstream enum."""
    for mode in SystemMode:
        assert SERVICE_SET_SYSTEM_MODE_SCHEMA(
            {"entity_id": "climate.house", "mode": mode.value}
        )["mode"] == mode.value

    with pytest.raises(vol.Invalid):
        SERVICE_SET_SYSTEM_MODE_SCHEMA(
            {"entity_id": "climate.house", "mode": "not_a_mode"}
        )


@pytest.mark.asyncio
async def test_set_system_mode_waits_and_refreshes(monkeypatch) -> None:
    """The action waits for the mode command before refreshing."""
    command = AsyncMock()
    system = SimpleNamespace(
        id="system-1",
        set_mode=AsyncMock(return_value=command),
    )
    coordinator = SimpleNamespace(
        data=SimpleNamespace(
            locations=[
                SimpleNamespace(
                    gateways=[SimpleNamespace(systems=[system])]
                )
            ]
        ),
        async_request_refresh=AsyncMock(),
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

    assert hass.services.async_register.call_args.args[:2] == (
        DOMAIN,
        SERVICE_SET_SYSTEM_MODE,
    )
    handler = hass.services.async_register.call_args.args[2]
    await handler(
        SimpleNamespace(
            data={"entity_id": "climate.house", "mode": SystemMode.AUTO.value}
        )
    )

    system.set_mode.assert_awaited_once_with(SystemMode.AUTO)
    command.wait.assert_awaited_once()
    coordinator.async_request_refresh.assert_awaited_once()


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
    handler = hass.services.async_register.call_args.args[2]

    with pytest.raises(
        HomeAssistantError, match="not an Evohome system climate entity"
    ):
        await handler(
            SimpleNamespace(
                data={"entity_id": "climate.unknown", "mode": SystemMode.AUTO.value}
            )
        )
