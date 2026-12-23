"""Tests for Evohome reset buttons."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.evohome_gui.button import (
    EvohomeSystemResetButton,
    EvohomeZoneResetButton,
    async_setup_entry,
)
from custom_components.evohome_gui.const import DOMAIN


@pytest.mark.asyncio
async def test_zone_reset_button_waits_and_refreshes() -> None:
    """Zone reset waits for the API command and refreshes state."""
    command = AsyncMock()
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        reset=AsyncMock(return_value=command),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data = AsyncMock()

    button = EvohomeZoneResetButton(coordinator, zone)

    assert button.device_info is not None
    assert button.device_info["identifiers"] == {(DOMAIN, "zone-1")}
    assert button.device_info["name"] == "Living room"
    assert button.name == "Reset zone"
    assert button.has_entity_name

    await button.async_press()
    zone.reset.assert_awaited_once()
    command.wait.assert_awaited_once()
    coordinator.async_refresh_data.assert_awaited_once()


@pytest.mark.asyncio
async def test_system_reset_button_waits_for_all_tasks() -> None:
    """System reset delegates to evohome-async and waits for all tasks."""
    tasks = [AsyncMock(), AsyncMock()]
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="Home"),
        reset=AsyncMock(return_value=tasks),
    )
    coordinator = MagicMock()
    coordinator.async_refresh_data = AsyncMock()

    button = EvohomeSystemResetButton(coordinator, system)

    assert button.device_info is not None
    assert button.device_info["identifiers"] == {(DOMAIN, "system-1")}
    assert button.device_info["name"] == "Home"
    assert button.device_info["model"] == "Evohome Controller"
    assert button.name == "Reset system mode"
    assert button.has_entity_name

    await button.async_press()

    system.reset.assert_awaited_once()
    for task in tasks:
        task.wait.assert_awaited_once()
    coordinator.async_refresh_data.assert_awaited_once()


@pytest.mark.asyncio
async def test_setup_entry_creates_reset_buttons_for_all_entities() -> None:
    """Set up system and zone reset buttons from the coordinator data."""
    zone = SimpleNamespace(
        id="zone-1",
        name="Living room",
        reset=AsyncMock(),
    )
    system = SimpleNamespace(
        id="system-1",
        location=SimpleNamespace(name="House"),
        zones=[zone],
        reset=AsyncMock(),
    )
    coordinator = SimpleNamespace(
        data=SimpleNamespace(
            locations=[SimpleNamespace(gateways=[SimpleNamespace(systems=[system])])]
        )
    )
    entry = SimpleNamespace(runtime_data=coordinator)
    add_entities = MagicMock()

    await async_setup_entry(MagicMock(), entry, add_entities)

    (entities,), _ = add_entities.call_args
    assert len(entities) == 2
    assert any(isinstance(entity, EvohomeSystemResetButton) for entity in entities)
    assert any(isinstance(entity, EvohomeZoneResetButton) for entity in entities)
