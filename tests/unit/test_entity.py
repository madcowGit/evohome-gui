"""Tests for Evohome zone discovery."""

from types import SimpleNamespace

from custom_components.evohome_gui.entity import get_zones


def test_get_zones_traverses_locations_gateways_and_systems() -> None:
    """Return zones from every system, including multiple Evohome locations."""
    zones = [object(), object(), object()]
    client = SimpleNamespace(
        locations=[
            SimpleNamespace(
                gateways=[
                    SimpleNamespace(
                        systems=[
                            SimpleNamespace(zones=zones[:1]),
                            SimpleNamespace(zones=zones[1:]),
                        ]
                    )
                ]
            ),
            SimpleNamespace(
                gateways=[SimpleNamespace(systems=[SimpleNamespace(zones=[])])]
            ),
        ]
    )

    assert get_zones(client) == zones
