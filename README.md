<p align="center">
  <img src="custom_components/zhonghong_http/brand/icon.png" alt="ZhongHong HTTP" width="104" height="104" />
</p>
<h1 align="center">ZhongHong HTTP · 中弘 VRF 空调</h1>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=deepjia&amp;repository=ha-zhonghong-http&amp;category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open in HACS / Marketplace" /></a>
  &nbsp;
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=zhonghong_http"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Add Integration" /></a>
</p>

本集成支持**部分可通过本地 HTTP 控制的中弘 VRF 网关**，可在 Home Assistant 中独立查看和控制每台室内机。兼容性取决于网关固件提供的 HTTP CGI 接口。集成支持直接返回 JSON 的 HTTP/0.9 风格响应，无需 Node-RED、MQTT、curl 或中弘 TCP/UDP 二进制协议。

This Home Assistant integration supports **select ZhongHong VRF gateways with local HTTP control**. It lets you monitor and control each indoor unit independently. Compatibility depends on the HTTP CGI interface provided by the gateway firmware. The integration handles HTTP/0.9-style responses containing raw JSON and runs without Node-RED, MQTT, curl or the proprietary ZhongHong TCP/UDP protocol.

**快速安装 · Quick start**

先点左侧按钮打开 Marketplace，安装后重启 Home Assistant，再点右侧按钮添加集成。<br>
Use the left button to open Marketplace. Install the integration, restart Home Assistant, then use the right button to start setup.

## 兼容性 · Compatibility

| 项目 · Item | 中文 | English |
| --- | --- | --- |
| 系统要求 · Requirements | Home Assistant Core 2026.12.0 或更高版本 | Home Assistant Core 2026.12.0 or later |
| 唯一实测机型 · Only model tested | **中弘 B17 米家＋有线网口版** | **ZhongHong B17, Mijia + wired Ethernet edition** |
| 实机验证 · Hardware tests | 在 Core 2026.12.2 上验证了分页读取、实体加载和卸载。 | Paginated reads, entity setup and unloading were verified on Core 2026.12.2. |
| 控制测试 · Control tests | 控制指令已通过模拟网关测试，实机写入尚待验证。 | Control commands passed simulated gateway tests. Writes to physical units remain unverified. |

**其他型号如何判断兼容性？** 网关需要支持通过 `/cgi-bin/api.html` 读取室内机状态（`f=17`）和写入设置（`f=18`）。仅能打开管理网页无法确认兼容。其他型号和固件的模式、风速和设备索引可能不同，首次控制建议先选一台室内机，对照墙控和网关网页确认结果。

**How can I check another model?** The gateway must support reading indoor unit states (`f=17`) and writing settings (`f=18`) through `/cgi-bin/api.html`. Access to a web interface alone does not establish compatibility. Modes, fan speeds and unit indices can vary by model and firmware. Start with one indoor unit and check the result on both the wall controller and the gateway web page.

## 安装与配置 · Installation and setup

1. 打开 Home Assistant 的 **Marketplace → 通过链接添加**，按提示连接 GitHub。<br>
   In Home Assistant, open **Marketplace → Add from link** and connect GitHub if prompted.
2. 粘贴下方仓库链接，选择 **Integration**，添加并安装 **ZhongHong HTTP**。<br>
   Paste the repository URL below, select **Integration**, then add and install **ZhongHong HTTP**.

   ```text
   https://github.com/deepjia/ha-zhonghong-http
   ```

3. 重启 Home Assistant。在 **设置 → 设备与服务 → 添加集成** 中搜索 **ZhongHong HTTP**。<br>
   Restart Home Assistant. Go to **Settings → Devices & services → Add integration** and search for **ZhongHong HTTP**.
4. 填写中弘网关的局域网 IPv4 地址、网页端口（默认 80）、用户名和密码。网关没有密码时可留空。<br>
   Enter the gateway’s local IPv4 address, web port (default 80), username and password. Leave the password blank if the gateway has none.

配置和重新配置时只读取状态。重新配置时请重新输入密码。<br>
Setup and reconfiguration only read device status. Re-enter the password when reconfiguring.

**手动安装 · Manual installation**

将整个 `custom_components/zhonghong_http` 目录复制到 Home Assistant 配置目录下的 `custom_components/` 中，然后从第 3 步继续。<br>
Copy the entire `custom_components/zhonghong_http` folder into `custom_components/` in your Home Assistant configuration directory, then continue from step 3.

[Marketplace 官方说明 · Official Marketplace guide](https://www.home-assistant.io/integrations/marketplace/)

**安全提示 · Security**

网关通过 HTTP Basic 认证，凭据在网络上传输时未经加密。请仅在可信局域网使用，避免将网关暴露到公网。Home Assistant 将登录信息保存在配置条目中，请妥善保管备份。

HTTP Basic authentication sends credentials over an unencrypted connection. Use a trusted local network and keep the gateway off the public internet. Home Assistant stores credentials in the config entry, so protect your backups.

## 功能与限制 · Features and limits

| 中文 | English |
| --- | --- |
| 每台室内机对应一个 `climate` 实体，按外机和内机地址识别，显示室温、目标温度、风速和报警代码。 | Each indoor unit has a `climate` entity identified by its outdoor and indoor addresses. It reports room temperature, target temperature, fan speed and alarm code. |
| 同一设备还有模式和风速两个 `select`，以及目标温度 `number`（18–30°C，步长 1°C）。它们共享轮询和指令队列。关机时调风速、温度不请求开机。选择非关闭模式会开机并沿用外机模式保护。 | Each device also exposes mode and fan speed as `select` entities and target temperature as a `number` (18–30°C in 1°C steps). All controls share polling and the command queue. Fan and temperature changes do not request power-on. Selecting a non-off mode requests power-on with the same outdoor-unit safeguards. |
| 自动化使用原始选项值。模式为 `off`、`cool`、`heat`、`dry`、`fan_only`，风速为 `auto`、`low`、`medium`、`high`、`silent`。 | Use raw option values in automations. Modes are `off`, `cool`, `heat`, `dry`, `fan_only`. Fan speeds are `auto`, `low`, `medium`, `high`, `silent`. |
| 支持开关、制冷、制热、除湿、送风和 18–30 °C 整度调温。未识别的运行模式显示为未知。 | Supports power, cooling, heating, dry mode, fan-only mode and a target of 18–30 °C in 1 °C steps. Unrecognized modes appear as unknown. |
| 风速可选自动、高、中、低、静音。静音取决于固件。 | Fan speeds include auto, high, medium, low and silent. Silent mode depends on firmware support. |
| 完整发现时自动添加新室内机。网关不再报告的设备显示为不可用。 | Full discovery adds new indoor units automatically. Units missing from the gateway response become unavailable. |

### 同外机冷热联动 · Shared outdoor unit mode changes

**默认开启。** 按网关返回的外机地址 `oa` 分组。请先确认地址与实际外机一致。若只想阻止冲突，请在集成配置中关闭自动切换。

**Enabled by default.** Rooms are grouped by outdoor address `oa`. Check that each address matches a physical outdoor unit. Turn off automatic switching in the integration options to reject conflicts instead.

| 操作 · Action | 同外机内机的行为 | Effect on rooms sharing the outdoor unit |
| --- | --- | --- |
| 制热 · Heat | 正在制冷或除湿的房间切到制热，各自保留温度和风速。 | Rooms cooling or drying switch to heat and keep their own setpoints and fan speeds. |
| 制冷、除湿 · Cool or dry | 制热中的房间切到所选模式。制冷和除湿彼此兼容。 | Heating rooms follow the selected mode. Cooling and dry modes can coexist. |
| 仅开机 · Power on | 记忆模式与当前冷热方向冲突时，仅新开的内机跟随外机方向。 | If the saved mode conflicts, only the unit being turned on follows the active direction. |
| 关机、送风、调温、调风速 · Off, fan-only, temperature or fan speed | 不改变其他房间。 | Other rooms are unaffected. |

其他已关机、纯送风或不同外机的内机不参与联动。开机或选模式前完整读取所有分页。多台同时换向时，部分参与联动的内机会短暂送风，随后恢复各自设定。每一步都会回读。操作超时、状态变化或回读失败可能导致部分房间已切换或停留在送风，请核对每台内机。集成不会自动回滚，也不会在后台改写墙控或其他客户端的指令。

Other rooms that are off, in fan-only mode or on another outdoor unit are excluded. Power-on and mode commands read all pages first. Some affected rooms may briefly run in fan-only mode during a reversal. Each step is verified. A timeout, unexpected state change or failed confirmation can leave some rooms switched or in fan-only mode. Check each unit. The integration does not roll back changes or enforce modes during background polling.

### 连续控制 · Consecutive commands

同一台室内机在 320 毫秒内收到的命令会合并。同一字段以最后一次设置为准，例如连续设置 23 °C、24 °C，最终目标为 24 °C。所有室内机共用一个读写队列。每次写入前重新读取状态，排队超过 18 秒的命令失效。

Commands for the same unit are batched over 320 ms. The last value for each setting wins. For example, setting 23 °C and then 24 °C within the window results in a 24 °C target. All units share serialized gateway access. The integration reads the latest state before writing and discards commands waiting longer than 18 seconds.

写入后最多回读三次。若写入响应超时，集成会检查实际状态，避免重复发送命令。无法确认时 Home Assistant 会报错，请核对网页和墙控。其他控制器仍可能在读写之间改变状态。

The integration checks the result up to three times. If the write response times out, it reads the state without resending the command. If confirmation fails, Home Assistant reports an error. Check the gateway page and wall controller, since another controller can change the state between a read and a write.

## 轮询和诊断 · Polling and diagnostics

在 **设置 → 设备与服务 → ZhongHong HTTP → 配置** 中调整参数。保存后集成会重新加载。<br>
Open **Settings → Devices & services → ZhongHong HTTP → Configure**. Saving changes reloads the integration.

| 选项 | Setting | 默认值 · Default | 范围 · Range |
| --- | --- | ---: | ---: |
| 相邻请求最短间隔 | Minimum gap between requests | 200 ms | 100–1000 ms |
| 至少一台开机 | Poll interval while any unit is on | 5 s | 3–60 s |
| 操作后快速轮询时长 | Fast polling duration after control | 15 s | 0–30 s |
| 全部关机 | Poll interval while all units are off | 15 s | 5–300 s |
| 完整分页发现 | Full discovery interval | 30 min | 1–1440 min |

通过本集成成功控制空调后，所有内机共用约每秒一次的状态刷新，默认持续 15 秒。再次操作成功会重新计时，普通轮询不会延长时间。到期后恢复运行或待机间隔。配置中的持续时间可设为 0–30 秒，设为 0 即可关闭。墙控操作本身不会触发快速轮询。

After a successful command through this integration, the gateway refreshes all units about once per second for 15 seconds by default. Another successful command restarts the window. Regular reads do not extend it. Normal active or idle polling resumes when the window expires. Set the duration to 0–30 seconds in the integration options, or use 0 to disable it. Wall controls alone do not start fast polling.

快速轮询沿用现有请求间隔、指令优先级和失败退避。网关响应慢或分页较多时，刷新可能超过一秒。

Fast polling respects request spacing, command priority and failure backoff. Slow responses or multiple pages can make a refresh take longer than one second.

首次发现时，集成用 `f=17` 逐页读取，直到返回空页。常规轮询只读取已知有效页。写入时用最新的 `idx` 调用 `f=18`。发现重复地址或索引会停止本次操作。

During discovery, the integration reads `f=17` pages until it receives an empty page. Routine polls read only known nonempty pages. Writes use `f=18` with the latest `idx`. Duplicate addresses or indices stop the operation.

已开始的读取会先完成，待执行的控制命令优先于下一轮后台轮询。轮询连续失败时，重试间隔依次为 5、10、20、40、60 秒，之后保持 60 秒，成功后恢复正常。登录失败需要重新认证。网关网页服务停止响应时仍可能需要人工处理。

Reads in progress finish first. Pending commands take priority over the next background poll. After consecutive failures, the polling delay rises to 5, 10, 20, 40 and then 60 seconds. It stays at 60 seconds until a successful read restores normal polling. Authentication failures require reauthentication. An unresponsive gateway web service may still need manual attention.

**诊断数据 · Diagnostic data**

新安装默认只启用「请求失败总数」。为减少活动日志和历史记录，「上次成功读取时间」和「最近一次请求耗时」默认禁用。升级会保留已有实体设置。可在网关设备页单独启用或禁用这两项，轮询频率和空调控制不受影响。下载诊断文件仍可查看这两项数据、有效页数、请求总数和连续轮询失败次数。文件不含登录信息、网关地址或房间名。

New installations enable only the failed request counter by default. The last successful snapshot time and last request duration start disabled to reduce activity and history writes. Upgrades preserve existing entity settings. You can toggle either sensor on the gateway device page without affecting polling or climate control. The diagnostics download still includes both values, the page count, total requests and consecutive polling failures. It excludes credentials, the gateway address and room names.

## 从 Node-RED 迁移 · Migrating from Node-RED

新集成会创建独立实体。现有 MQTT 实体和自动化引用不会自动迁移。<br>
The integration creates new entities. Existing MQTT entities and automation references do not migrate automatically.

1. 备份原流程，核对新实体的地址和温度。<br>
   Back up the original flow and verify each new entity’s address and temperatures.
2. 暂停对应的旧控制流程，再逐台测试新实体，避免两个控制器同时写入。<br>
   Pause the old control flow before testing each new entity to avoid simultaneous writes.
3. 更新自动化中的实体引用。若需回退，先停用本集成，再恢复原流程和引用。<br>
   Update entity references in automations. To roll back, disable this integration first, then restore the old flow and references.

## 开发与发布 · Development and releases

测试使用模拟数据，不会向真实设备发送控制命令。<br>
Tests use synthetic data and send no commands to physical devices.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install homeassistant==2026.12.2
.venv/bin/python -m unittest discover -s tests -v
```

合并到 `main` 后，推送与 `manifest.json` 版本匹配的标签，例如 `v0.2.1`。GitHub Actions 会运行测试、核对版本，并在通过后发布。如有 `notes/<tag>.md`，会将其用作发布说明。

After merging to `main`, push a tag matching the version in `manifest.json`, such as `v0.2.1`. GitHub Actions runs the tests, checks the version and publishes the release on success. It uses `notes/<tag>.md` for release notes when available.

独立社区项目，采用 [MIT 许可证](LICENSE)。<br>
An independent community project released under the [MIT License](LICENSE).
