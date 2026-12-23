![HASSfest & HACS](https://github.com/madcowGit/evohome-gui/actions/workflows/validate.yml/badge.svg)
![pytest](https://github.com/madcowGit/evohome-gui/actions/workflows/tests.yml/badge.svg)
[![Coverage](https://raw.githubusercontent.com/madcowGit/evohome-gui/badges/coverage.svg)](https://github.com/madcowGit/evohome-gui/actions/workflows/coverage.yml)
# Evohome GUI for Home Assistant

A custom Home Assistant integration for Resideo Evohome heating systems using the Evohome cloud API.

## Features

- Discovers Evohome locations and zones from a cloud account
- Provides system and zone climate entities
- Reads temperatures with 0.1 °C precision
- Supports zone target temperatures and temperature resolution reported by Evohome
- Supports follow-schedule, temporary override, and permanent override modes
- Provides reset buttons for systems and individual zones
- Provides actions to change system mode and refresh account data
- Supports reauthentication when account credentials become invalid

Cooling is not supported by the upstream Evohome API.

## Requirements

- A running Home Assistant installation
- HACS, for the recommended installation method
- A Resideo Evohome account with at least one location

## Installation

### HACS

1. Open **HACS > Integrations**.
2. Select **Custom repositories** from the HACS menu.
3. Add `https://github.com/madcowGit/evohome-gui` as an **Integration**.
4. Find **Evohome GUI**, download it, and restart Home Assistant.

### Manual installation

1. Download this repository.
2. Copy the `custom_components/evohome_gui` directory into:

   ```text
   <home-assistant-config>/custom_components/
   ```

3. Restart Home Assistant.

## Configuration

1. Go to **Settings > Devices & services**.
2. Select **Add integration**.
3. Search for **Evohome GUI**.
4. Enter your Evohome account email and password.
5. Set the update interval from 60 seconds to 3600 seconds.

The default update interval is **300 seconds**. You can change it under **Configure** on the integration entry. An interval of **180 seconds** is expected and is not to exceed vendor limits. Longer intervals reduce the number of Evohome cloud requests.

If credentials become invalid, Home Assistant will offer the reauthentication flow. Enter the account password to update and reload the integration.

## Entities

| Device | Entity | Purpose |
| --- | --- | --- |
| Evohome controller | Controller climate | Shows the average measured temperature of the controller's zones and controls heating/off state and Evohome system presets. |
| Evohome controller | System mode sensor | Reports the controller's current Evohome operating mode. |
| Evohome controller | Reset system mode button | Sets the controller back to automatic mode and resets overrides. |
| Evohome zone | Zone climate | Reports measured and target temperature and controls heat/off state and follow-schedule, temporary override, or permanent override presets. |
| Evohome zone | Temperature sensor | Reports the zone's measured temperature. |
| Evohome zone | Target temperature sensor | Reports the zone's target temperature. |
| Evohome zone | Mode sensor | Reports whether the zone is heating or off. |
| Evohome zone | Preset sensor | Reports the zone's active preset or override mode. |
| Evohome zone | Reset zone button | Clears an individual zone override and resumes normal operation. |

Measured temperatures use the legacy Evohome API to retain 0.1 °C precision. The integration makes an additional API request during each update. If the legacy API is temporarily unavailable, it logs a warning and uses the standard API reading.

Zone target temperatures follow the zone's configured minimum, maximum, and temperature resolution. Setting a zone to off sets its target to the configured minimum; turning it back on resumes the zone schedule.

All reset, mode, and temperature changes wait for Evohome to confirm the command before refreshing entity state.

## Actions

| Action | Target | Purpose |
| --- | --- | --- |
| `evohome_gui.set_system_mode` | Evohome controller climate | Sets the controller mode to `auto`, `auto_with_eco`, `auto_with_reset`, `away`, `custom`, `day_off`, `heating_off`, `off`, `heat`, or `cool`. |
| `evohome_gui.refresh_data` | All active Evohome controllers | Refreshes every active Evohome account immediately. |
| `evohome_gui.refresh_data_with_delay` | All active Evohome controllers | Refreshes every active Evohome account after a delay in seconds. |

### Set a controller mode

```yaml
action: evohome_gui.set_system_mode
target:
  entity_id: climate.my_evohome_controller
data:
  mode: away
```

### Refresh Evohome data

Refresh every active Evohome controller immediately:

```yaml
action: evohome_gui.refresh_data
```

Refresh every active Evohome controller after a delay:

```yaml
action: evohome_gui.refresh_data_with_delay
data:
  delay: 30
```

## Remove the integration

Go to **Settings > Devices & services**, open **Evohome GUI**, select the menu, and choose **Delete**. Home Assistant removes the integration entry. Cached OAuth tokens are stored separately in Home Assistant storage.

## Development

### Dev container

Open the repository in VS Code and choose **Dev Containers: Reopen in Container**. The container installs pinned Home Assistant and development dependencies.

Start a local Home Assistant instance with:

```bash
scripts/develop
```

The instance is available on port `8123`. Integration files are loaded from `custom_components/`.

### Tests

Run the unit tests and lint locally:

```bash
python3 -m pytest -q --cov=custom_components.evohome_gui.config_flow --cov-branch --cov-fail-under=100 tests/unit
python3 -m ruff check .
```

Unit tests and lint run automatically on pushes and pull requests.

A manually triggered live test can check real Evohome credentials without changing thermostat settings:

1. Add repository Actions secrets named `EVOHOME_USERNAME` and `EVOHOME_PASSWORD`.
2. Open **Actions > Evohome live tests > Run workflow**.

Keep the workflow restricted to trusted maintainers because it uses account credentials.

## Thanks to all previous work done to make this possible

- [evohome-async](https://github.com/zxdavb/evohome-async)
- [Integration blueprint](https://github.com/ludeeus/integration_blueprint)
- [Dev container tutorial](https://helgeklein.com/blog/developing-custom-integrations-for-home-assistant-getting-started/)
- [Original Home Assistant evohome integration](https://www.home-assistant.io/integrations/evohome/)
