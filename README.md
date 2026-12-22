# Evohome GUI

Home Assistant integration for Resideo Evohome systems. It uses the Evohome cloud API and supports zone temperatures and target temperature control. Cooling is not supported by the upstream API.

Supports
- multiple zones, multiple locations
- reset
- operating modes
- config_flow


## Installation

### HACS (Custom Repository)
1. Open HACS > Integrations.
2. Add this repository as a custom repository (Category: Integration).
3. Install **Evohome GUI** and restart Home Assistant.

### Manual
1. Copy `custom_components/evohome_gui/` into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.

## Configuration
1. Go to **Settings > Devices & services > Add Integration**.
2. Search for **Evohome GUI**.
3. Enter your Evohome account email, password, and update interval.
4. Click **Configure** on the integration card to change the update interval. If credentials become invalid, Home Assistant will prompt you to reauthenticate.

The update interval can be set between 60 seconds and 1 hour. A longer interval reduces unnecessary cloud requests.

## Entities

Each Evohome heating zone provides:

- A climate entity with measured temperature, target temperature, and heat/off controls.
- Sensors for measured temperature, target temperature, heat/off mode, and the active preset.

Measured temperatures use the legacy Evohome API to retain 0.1 °C precision. The
integration makes an additional API request during each update; target temperature
steps continue to follow each zone's configured resolution. If the legacy API is
temporarily unavailable, a warning is logged and the standard API readings are used.

Setting a zone to off sets its target to its configured minimum. Turning it back on resumes its schedule. Changes are sent to Evohome and confirmed before Home Assistant refreshes the entities.

## Actions

The `evohome_gui.set_system_mode` action sets a system climate entity to a selected mode: `auto`, `auto_with_eco`, `auto_with_reset`, `away`, `custom`, `day_off`, `heating_off`, `off`, `heat`, or `cool`. Select the system climate entity and mode in an automation or script. After Evohome completes the command, the integration immediately requests refreshed system state. Reset, climate mode, and temperature changes refresh in the same way.

Use `evohome_gui.refresh_data` to refresh all active Evohome systems immediately, or `evohome_gui.refresh_data_with_delay` to refresh after a specified number of seconds.

## Removing the integration

Go to **Settings > Devices & services**, open **Evohome GUI**, select the menu, and choose **Delete**. Home Assistant removes the integration entry. The cached OAuth tokens are stored separately in Home Assistant storage.

## Testing

### Development container

Open the repository in VS Code and choose **Dev Containers: Reopen in Container**. The container installs the pinned Home Assistant and development dependencies. Start a local Home Assistant instance with:

```bash
scripts/develop
```

The instance is available on port `8123`. Integration files are loaded from `custom_components/`.

### Tests

Run the unit tests and lint locally with:

```bash
python3 -m pytest -q --cov=custom_components.evohome_gui.config_flow --cov-branch --cov-fail-under=100 tests/unit
python3 -m ruff check .
```

Unit tests and lint run automatically on pushes and pull requests. A separate, manually triggered live test can check real Evohome credentials without logging in on every CI run:

1. Add repository Actions secrets named `EVOHOME_USERNAME` and `EVOHOME_PASSWORD`.
2. Open **Actions > Evohome live tests > Run workflow**.

The live test only reads account configuration and current location status; it does not change thermostat settings. Keep the workflow restricted to trusted maintainers because it uses account credentials.

## Acknowledgement
* [ZXDAVB evohome-async](https://github.com/zxdavb/evohome-async)
* [Ludeeus integration blueprint](https://github.com/ludeeus/integration_blueprint)
* [devcontainer tutorial](https://helgeklein.com/blog/developing-custom-integrations-for-home-assistant-getting-started/)
