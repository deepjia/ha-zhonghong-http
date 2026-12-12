<p align="center">
  <img src="custom_components/zhonghong_http/brand/icon.png" alt="ZhongHong HTTP" width="104" height="104" />
</p>
<h1 align="center">ZhongHong HTTP · 中弘空调</h1>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=deepjia&amp;repository=ha-zhonghong-http&amp;category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open in HACS / Marketplace" /></a>
  &nbsp;
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=zhonghong_http"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Add Integration" /></a>
</p>

安装时先点左侧按钮打开 Marketplace。安装并重启 Home Assistant 后，点右侧按钮添加集成。

Home Assistant 自定义集成，面向提供网页空调管理功能的中弘 B17 有线网关。通过本地 HTTP CGI 读取和控制室内机，支持直接返回 JSON 的 HTTP/0.9 风格响应。无需 Node-RED、MQTT、curl 或中弘 TCP/UDP 二进制协议。

支持 Home Assistant Core 2026.12.0 及以上版本。开发时在 Core 2026.12.2 上验证了 B17 米家有线版的分页读取、实体加载和卸载。控制路径已用模拟网关测试，真实设备写入尚待验证。不同固件的模式、风速与索引可能不同。请先用一台室内机核对墙控和网页。

## 从 Marketplace 安装

1. 在 Home Assistant 打开 Marketplace，选择「通过链接添加」（Add from link）。按提示连接 GitHub。
2. 填入 `https://github.com/deepjia/ha-zhonghong-http`，选择 Integration，添加并安装 **ZhongHong HTTP**。
3. 重启 Home Assistant。在「设置 → 设备与服务 → 添加集成」中搜索 **ZhongHong HTTP**。
4. 输入网关的局域网 IPv4 地址、网页端口（默认 80）、用户名和密码。空密码可留空。配置和重新配置均只查询状态，重新配置时需要重新输入密码。

也可以将仓库中的 `custom_components/zhonghong_http` 完整复制到 HA 配置目录下对应位置，再从第 3 步继续。参见 [Marketplace 官方说明](https://www.home-assistant.io/integrations/marketplace/)。

本集成使用 HTTP Basic 认证，局域网内凭据未经加密。仅在可信网络使用，请勿将网关暴露到公网。HA 将登录信息保存到配置条目，请保护好备份。

## 功能和限制

- 按外机和内机地址生成独立 climate 实体，显示室温、目标温度、风速及报警代码。新增室内机会在完整发现时自动加入，消失的设备会显示为不可用。
- 开关、制冷、制热、除湿、送风，18–30 °C 整度调温，自动、高、中、低、静音风速。静音取决于固件。未识别的运行模式显示为未知。
- 首次使用 `f=17` 分页读取到空页，后续只读取已知有效页。以当前返回的 idx 写入 `f=18`。发现重复地址或索引会停止操作。
- 同一室内机在 320 毫秒窗口内的命令合并，同一字段以最后一次为准。所有室内机共用一把读写锁。执行前重新读取最新状态，超过 18 秒的排队命令失效。
- 写入后最多回读三次。响应超时时只核对实际状态，避免重复写入。回读未确认会向 HA 返回错误，请以网页和墙控为准。其他控制器在读写之间的操作仍可能发生冲突。

## 轮询和诊断

在「设置 → 设备与服务 → ZhongHong HTTP → 配置」中调整以下选项。保存后集成会重新加载。

| 选项 | 默认 | 范围 |
| --- | --- | --- |
| 相邻请求之间的最短等待 | 200 毫秒 | 100–1000 毫秒 |
| 至少一台开机 | 5 秒 | 3–60 秒 |
| 全部关机 | 15 秒 | 5–300 秒 |
| 完整分页发现 | 30 分钟 | 1–1440 分钟 |

后台轮询会等待待执行的控制命令。已开始的读取会先完成。轮询连续失败时，重试间隔依次为 5、10、20、40、60 秒，之后保持 60 秒，成功后恢复正常。登录失败需要重新认证。各客户端之间不共享锁，网关网页服务失去响应时仍可能需要人工处理。

网关诊断传感器显示最近一次成功请求的耗时、集成加载以来的请求失败总数和上次成功读取整组状态的时间。下载诊断文件还可查看有效页数、累计请求数及连续轮询失败次数。文件不包含登录信息、网关地址或房间名。

## 从 Node-RED 迁移

新集成会创建新的实体，原有 MQTT 实体和引用它们的自动化不会自动迁移。保留原流程备份，先核对新实体的地址和温度，再暂停对应的旧控制流程，逐台验证并更新自动化引用。避免两套控制同时向网关写入。需要回退时先停用本集成，再启用原流程。

## Development

Local climate integration for ZhongHong B17 gateways with a compatible web CGI. Tests use synthetic data and do not send commands to physical devices.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install homeassistant==2026.12.2
.venv/bin/python -m unittest discover -s tests -v
```

Push a tag matching the manifest version (for example `v0.2.0`) after merging to main. GitHub Actions runs the tests, checks the version and publishes a release with notes from `notes/<tag>.md` when available.

MIT licensed. This is an independent community project.
