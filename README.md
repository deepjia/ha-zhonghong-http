<p align="center">
  <img src="custom_components/zhonghong_http/brand/icon.png" alt="ZhongHong HTTP" width="104" height="104" />
</p>
<h1 align="center">ZhongHong HTTP for Home Assistant</h1>

<p align="center"><a href="README.zh-CN.md">中文说明</a></p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=deepjia&amp;repository=ha-zhonghong-http&amp;category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open in HACS / Marketplace" /></a>
  &nbsp;
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=zhonghong_http"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Add integration" /></a>
</p>

This Home Assistant integration supports **select ZhongHong VRF gateways with local HTTP control**. It lets you monitor and control each indoor unit independently. Compatibility depends on the HTTP CGI interface provided by the gateway firmware. The integration handles HTTP/0.9-style responses containing raw JSON and runs without Node-RED, MQTT, curl or the proprietary ZhongHong TCP/UDP protocol.

**Quick start**

Use the left button to open Marketplace. Install the integration, restart Home Assistant, then use the right button to start setup.

<p align="center">
  <img src="docs/images/climate.jpg" width="338" alt="Native Home Assistant climate dialog with current and target temperatures, mode and fan speed" />
  <img src="docs/images/unit.jpg" width="336" alt="Living room unit off, set to 22°C with automatic fan speed and a room temperature of 23°C" /><br />
  <em>Each indoor unit has its own fan speed, mode and target temperature controls.</em>
</p>

## Compatibility

| Item | Details |
| --- | --- |
| Requirements | Home Assistant Core 2026.12.0 or later |
| Only model tested | **ZhongHong B17, Mijia + wired Ethernet edition** |
| Hardware tests | Paginated reads, entity setup and unloading were verified on Core 2026.12.2. |
| Control tests | Control commands passed simulated gateway tests. Writes to physical units remain unverified. |

**How can I check another model?** The gateway must support reading indoor unit states (`f=17`) and writing settings (`f=18`) through `/cgi-bin/api.html`. Access to a web interface alone does not establish compatibility. Modes, fan speeds and unit indices can vary by model and firmware. Start with one indoor unit and check the result on both the wall controller and the gateway web page.

## Installation and setup

1. In Home Assistant, open **Marketplace → Add from link** and connect GitHub if prompted.
2. Paste the repository URL below, select **Integration**, then add and install **ZhongHong HTTP**.

   ```text
   https://github.com/deepjia/ha-zhonghong-http
   ```

3. Restart Home Assistant. Go to **Settings → Devices & services → Add integration** and search for **ZhongHong HTTP**.
4. Enter the gateway’s local IPv4 address, web port (default 80), username and password. Leave the password blank if the gateway has none.

Setup and reconfiguration only read device status. Re-enter the password when reconfiguring.

**Manual installation**

Copy the entire `custom_components/zhonghong_http` folder into `custom_components/` in your Home Assistant configuration directory, then continue from step 3.

[Official Marketplace guide](https://www.home-assistant.io/integrations/marketplace/)

**Security**

HTTP Basic authentication sends credentials over an unencrypted connection. Use a trusted local network and keep the gateway off the public internet. Home Assistant stores credentials in the config entry, so protect your backups.

## Features and limits

- Each indoor unit has a `climate` entity identified by its outdoor and indoor addresses. It reports room temperature, target temperature, fan speed and alarm code.
- Each device also exposes mode and fan speed as `select` entities and target temperature as a `number` (18–30°C in 1°C steps). All controls share polling and the command queue. Fan and temperature changes do not request power-on. Selecting a non-off mode requests power-on with the same outdoor-unit safeguards.
- Use raw option values in automations. Modes are `off`, `cool`, `heat`, `dry`, `fan_only`. Fan speeds are `auto`, `low`, `medium`, `high`, `silent`.
- Supports power, cooling, heating, dry mode, fan-only mode and a target of 18–30 °C in 1 °C steps. Unrecognized modes appear as unknown.
- Fan speeds include auto, high, medium, low and silent. Silent mode depends on firmware support.
- Full discovery adds new indoor units automatically. Units missing from the gateway response become unavailable.

### Shared outdoor unit mode changes

**Enabled by default.** Rooms are grouped by outdoor address `oa`. Check that each address matches a physical outdoor unit. Turn off automatic switching in the integration options to reject conflicts instead.

| Action | Effect on rooms sharing the outdoor unit |
| --- | --- |
| Heat | Rooms cooling or drying switch to heat and keep their own setpoints and fan speeds. |
| Cool or dry | Heating rooms follow the selected mode. Cooling and dry modes can coexist. |
| Power on | If the saved mode conflicts, only the unit being turned on follows the active direction. |
| Off, fan-only, temperature or fan speed | Other rooms are unaffected. |

Other rooms that are off, in fan-only mode or on another outdoor unit are excluded. Power-on and mode commands read all pages first. Some affected rooms may briefly run in fan-only mode during a reversal. Each step is verified. A timeout, unexpected state change or failed confirmation can leave some rooms switched or in fan-only mode. Check each unit. The integration does not roll back changes or enforce modes during background polling.

### Consecutive commands

Commands for the same unit are batched over 320 ms. The last value for each setting wins. For example, setting 23 °C and then 24 °C within the window results in a 24 °C target. All units share serialized gateway access. The integration reads the latest state before writing and discards commands waiting longer than 18 seconds.

The integration checks the result up to three times. If the write response times out, it reads the state without resending the command. If confirmation fails, Home Assistant reports an error. Check the gateway page and wall controller, since another controller can change the state between a read and a write.

## Polling and diagnostics

Open **Settings → Devices & services → ZhongHong HTTP → Configure**. Saving changes reloads the integration.

<p align="center">
  <img src="docs/images/options.jpg" width="464" alt="Gateway settings for request spacing, polling, discovery and heating or cooling conflicts" /><br />
  <em>The bottom switch controls whether to switch conflicting units on the same outdoor system or reject the request.</em>
</p>

| Setting | Default | Range |
| --- | ---: | ---: |
| Minimum gap between requests | 200 ms | 100–1000 ms |
| Poll interval while any unit is on | 5 s | 3–60 s |
| Fast polling duration after control | 15 s | 0–30 s |
| Poll interval while all units are off | 15 s | 5–300 s |
| Full discovery interval | 30 min | 1–1440 min |

After a successful command through this integration, the gateway refreshes all units about once per second for 15 seconds by default. Another successful command restarts the window. Regular reads do not extend it. Normal active or idle polling resumes when the window expires. Set the duration to 0–30 seconds in the integration options, or use 0 to disable it. Wall controls alone do not start fast polling.

Fast polling respects request spacing, command priority and failure backoff. Slow responses or multiple pages can make a refresh take longer than one second.

During discovery, the integration reads `f=17` pages until it receives an empty page. Routine polls read only known nonempty pages. Writes use `f=18` with the latest `idx`. Duplicate addresses or indices stop the operation.

Reads in progress finish first. Pending commands take priority over the next background poll. After consecutive failures, the polling delay rises to 5, 10, 20, 40 and then 60 seconds. It stays at 60 seconds until a successful read restores normal polling. Authentication failures require reauthentication. An unresponsive gateway web service may still need manual attention.

**Diagnostic data**

New installations enable only the failed request counter by default. The last successful snapshot time and last request duration start disabled to reduce activity and history writes. Upgrades preserve existing entity settings. You can toggle either sensor on the gateway device page without affecting polling or climate control. The diagnostics download still includes both values, the page count, total requests and consecutive polling failures. It excludes credentials, the gateway address and room names.

## Migrating from Node-RED

The integration creates new entities. Existing MQTT entities and automation references do not migrate automatically.

1. Back up the original flow and verify each new entity’s address and temperatures.
2. Pause the old control flow before testing each new entity to avoid simultaneous writes.
3. Update entity references in automations. To roll back, disable this integration first, then restore the old flow and references.

## Development and releases

Tests use synthetic data and send no commands to physical devices.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install homeassistant==2026.12.2
.venv/bin/python -m unittest discover -s tests -v
```

After merging to `main`, push a tag matching the version in `manifest.json`, such as `v0.2.1`. GitHub Actions runs the tests, checks the version and publishes the release on success. It uses `notes/<tag>.md` for release notes when available.

An independent community project released under the [MIT License](LICENSE).
