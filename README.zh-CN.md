<p align="center">
  <img src="custom_components/zhonghong_http/brand/icon.png" alt="ZhongHong HTTP" width="104" height="104" />
</p>
<h1 align="center">中弘 VRF 空调 · ZhongHong HTTP</h1>

<p align="center"><a href="README.md">English</a></p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=deepjia&amp;repository=ha-zhonghong-http&amp;category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="在 HACS / Marketplace 中打开" /></a>
  &nbsp;
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=zhonghong_http"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="添加集成" /></a>
</p>

本集成支持**部分可通过本地 HTTP 控制的中弘 VRF 网关**，可在 Home Assistant 中独立查看和控制每台室内机。兼容性取决于网关固件提供的 HTTP CGI 接口。集成支持直接返回 JSON 的 HTTP/0.9 风格响应，无需 Node-RED、MQTT、curl 或中弘 TCP/UDP 二进制协议。

**快速安装**

先点左侧按钮打开 Marketplace，安装后重启 Home Assistant，再点右侧按钮添加集成。

<p align="center">
  <img src="docs/images/climate.jpg" width="338" alt="Home Assistant 原生温控面板，显示当前温度、设定温度、模式和风速" />
  <img src="docs/images/unit.jpg" width="336" alt="客厅空调已关闭，目标温度 22°C，当前室温 23°C，风速自动" /><br />
  <em>每台室内机的设备页都可以单独调节风速、模式和目标温度。</em>
</p>

## 兼容性

| 项目 | 说明 |
| --- | --- |
| 系统要求 | Home Assistant Core 2026.12.0 或更高版本 |
| 唯一实测机型 | **中弘 B17 米家＋有线网口版** |
| 实机验证 | 在 Core 2026.12.2 上验证了分页读取、实体加载和卸载。 |
| 控制测试 | 控制指令已通过模拟网关测试，实机写入尚待验证。 |

**其他型号如何判断兼容性？** 网关需要支持通过 `/cgi-bin/api.html` 读取室内机状态（`f=17`）和写入设置（`f=18`）。仅能打开管理网页无法确认兼容。其他型号和固件的模式、风速和设备索引可能不同，首次控制建议先选一台室内机，对照墙控和网关网页确认结果。

## 安装与配置

1. 打开 Home Assistant 的 **Marketplace → 通过链接添加**，按提示连接 GitHub。
2. 粘贴下方仓库链接，选择 **Integration**，添加并安装 **ZhongHong HTTP**。

   ```text
   https://github.com/deepjia/ha-zhonghong-http
   ```

3. 重启 Home Assistant。在 **设置 → 设备与服务 → 添加集成** 中搜索 **ZhongHong HTTP**。
4. 填写中弘网关的局域网 IPv4 地址、网页端口（默认 80）、用户名和密码。网关没有密码时可留空。

配置和重新配置时只读取状态。重新配置时请重新输入密码。

**手动安装**

将整个 `custom_components/zhonghong_http` 目录复制到 Home Assistant 配置目录下的 `custom_components/` 中，然后从第 3 步继续。

[Marketplace 官方说明](https://www.home-assistant.io/integrations/marketplace/)

**安全提示**

网关通过 HTTP Basic 认证，凭据在网络上传输时未经加密。请仅在可信局域网使用，避免将网关暴露到公网。Home Assistant 将登录信息保存在配置条目中，请妥善保管备份。

## 功能与限制

- 每台室内机对应一个 `climate` 实体，按外机和内机地址识别，显示室温、目标温度、风速和报警代码。
- 同一设备还有模式和风速两个 `select`，以及目标温度 `number`（18–30°C，步长 1°C）。它们共享轮询和指令队列。关机时调风速、温度不请求开机。选择非关闭模式会开机并沿用外机模式保护。
- 自动化使用原始选项值。模式为 `off`、`cool`、`heat`、`dry`、`fan_only`，风速为 `auto`、`low`、`medium`、`high`、`silent`。
- 支持开关、制冷、制热、除湿、送风和 18–30 °C 整度调温。未识别的运行模式显示为未知。
- 风速可选自动、高、中、低、静音。静音取决于固件。
- 完整发现时自动添加新室内机。网关不再报告的设备显示为不可用。

### 同外机冷热联动

**默认开启。** 按网关返回的外机地址 `oa` 分组。请先确认地址与实际外机一致。若只想阻止冲突，请在集成配置中关闭自动切换。

| 操作 | 同外机内机的行为 |
| --- | --- |
| 制热 | 正在制冷或除湿的房间切到制热，各自保留温度和风速。 |
| 制冷、除湿 | 制热中的房间切到所选模式。制冷和除湿彼此兼容。 |
| 仅开机 | 记忆模式与当前冷热方向冲突时，仅新开的内机跟随外机方向。 |
| 关机、送风、调温、调风速 | 不改变其他房间。 |

其他已关机、纯送风或不同外机的内机不参与联动。开机或选模式前完整读取所有分页。多台同时换向时，部分参与联动的内机会短暂送风，随后恢复各自设定。每一步都会回读。操作超时、状态变化或回读失败可能导致部分房间已切换或停留在送风，请核对每台内机。集成不会自动回滚，也不会在后台改写墙控或其他客户端的指令。

### 连续控制

同一台室内机在 320 毫秒内收到的命令会合并。同一字段以最后一次设置为准，例如连续设置 23 °C、24 °C，最终目标为 24 °C。所有室内机共用一个读写队列。每次写入前重新读取状态，排队超过 18 秒的命令失效。

写入后最多回读三次。若写入响应超时，集成会检查实际状态，避免重复发送命令。无法确认时 Home Assistant 会报错，请核对网页和墙控。其他控制器仍可能在读写之间改变状态。

## 轮询和诊断

在 **设置 → 设备与服务 → ZhongHong HTTP → 配置** 中调整参数。保存后集成会重新加载。

<p align="center">
  <img src="docs/images/options.jpg" width="464" alt="网关通信设置中的请求间隔、轮询周期、完整发现间隔和冷暖冲突选项" /><br />
  <em>底部开关决定同一外机下的室内机发生冷暖冲突时，自动切换还是拒绝操作。</em>
</p>

| 选项 | 默认值 | 范围 |
| --- | ---: | ---: |
| 相邻请求最短间隔 | 200 ms | 100–1000 ms |
| 至少一台开机 | 5 s | 3–60 s |
| 操作后快速轮询时长 | 15 s | 0–30 s |
| 全部关机 | 15 s | 5–300 s |
| 完整分页发现 | 30 min | 1–1440 min |

通过本集成成功控制空调后，所有内机共用约每秒一次的状态刷新，默认持续 15 秒。再次操作成功会重新计时，普通轮询不会延长时间。到期后恢复运行或待机间隔。配置中的持续时间可设为 0–30 秒，设为 0 即可关闭。墙控操作本身不会触发快速轮询。

快速轮询沿用现有请求间隔、指令优先级和失败退避。网关响应慢或分页较多时，刷新可能超过一秒。

首次发现时，集成用 `f=17` 逐页读取，直到返回空页。常规轮询只读取已知有效页。写入时用最新的 `idx` 调用 `f=18`。发现重复地址或索引会停止本次操作。

已开始的读取会先完成，待执行的控制命令优先于下一轮后台轮询。轮询连续失败时，重试间隔依次为 5、10、20、40、60 秒，之后保持 60 秒，成功后恢复正常。登录失败需要重新认证。网关网页服务停止响应时仍可能需要人工处理。

**诊断数据**

新安装默认只启用「请求失败总数」。为减少活动日志和历史记录，「上次成功读取时间」和「最近一次请求耗时」默认禁用。升级会保留已有实体设置。可在网关设备页单独启用或禁用这两项，轮询频率和空调控制不受影响。下载诊断文件仍可查看这两项数据、有效页数、请求总数和连续轮询失败次数。文件不含登录信息、网关地址或房间名。

## 从 Node-RED 迁移

新集成会创建独立实体。现有 MQTT 实体和自动化引用不会自动迁移。

1. 备份原流程，核对新实体的地址和温度。
2. 暂停对应的旧控制流程，再逐台测试新实体，避免两个控制器同时写入。
3. 更新自动化中的实体引用。若需回退，先停用本集成，再恢复原流程和引用。

## 开发与发布

测试使用模拟数据，不会向真实设备发送控制命令。

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install homeassistant==2026.12.2
.venv/bin/python -m unittest discover -s tests -v
```

合并到 `main` 后，推送与 `manifest.json` 版本匹配的标签，例如 `v0.2.1`。GitHub Actions 会运行测试、核对版本，并在通过后发布。如有 `notes/<tag>.md`，会将其用作发布说明。

独立社区项目，采用 [MIT 许可证](LICENSE)。
