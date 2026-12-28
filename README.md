[English](README.en.md) · [下载 Windows 版](https://github.com/Tpare123/AppProxySwitch/releases/latest) · [第一次使用](#start) · [分流实测](docs/routing-check.md) · [问题反馈](https://github.com/Tpare123/AppProxySwitch/issues)

# <img src="assets/app-route.png" width="40" alt=""> 应用代理开关 AppProxySwitch · Windows 按应用分流

**只想让 Codex 走代理，Edge 直连。临时要用浏览器查资料，能不能让它也走代理，查完再切回来？**

如果你已经在用 Clash Verge Rev，可以从运行列表里逐个选择要走代理的应用，把两种选择存成预设。以后右键托盘就能切换。节点仍在 Clash 里选，切换后还能查看每个应用实际建立的连接。

**Windows 10/11 x64** · [v1.0.3](https://github.com/Tpare123/AppProxySwitch/releases/tag/v1.0.3) · [MIT](LICENSE) · 免费开源 · 中文界面

<img src="docs/app-presets.gif" width="830" alt="从「只写代码」预设开始，勾选 Microsoft Edge 并保存为「边写边查」，再从托盘菜单切回仅选中 Codex 的预设。">

**14 秒操作演示** · v1.0.3 预览模式实录，使用虚构应用数据。切换预设只保存选择，点击「开始接管」后才改变分流。[查看静态全图（v1.0.2）](docs/preview.png)

> **先看是否适合你。** 接管需要 Mihomo 和 TUN。勾选的应用共用一个代理组，其余默认直连。接管期间，应用规则临时取代订阅里的分流规则。工具不提供节点或订阅。

Per-app proxy switches for Windows and Clash Verge Rev. Use tray presets for process routing, inspect live connections and restore your normal rules when you finish. [English guide →](README.en.md)

## 一次选好，两套用法

假设你要在两种工作状态之间切换。下面是自己可以创建的预设，名称和应用都可以改。

| 你从托盘选择 | Codex | Microsoft Edge | 其他未选应用 |
| --- | --- | --- | --- |
| 只写代码 | 共用代理组 | 直连 | 直连 |
| 边写边查 | 共用代理组 | 共用代理组 | 直连 |
| 一键恢复原状 | 交回 Clash | 交回 Clash | 交回 Clash |

**前两行是接管后的目标路线**。最后一行是退出接管的操作。比如原来 Clash 处于全局模式，恢复后 Edge 可能重新走代理。**关掉 Edge 开关和结束接管是两件事。**

## 已经有 Clash，为什么还要装它？

- **经常换应用组合。** 第一次从运行列表里选应用，以后从托盘切整套预设。换节点仍用 Clash，无需给每套预设重新指定节点。
- **同名程序要分开。** 两个安装目录下都有 `editor.exe` 时，可以看目录选其中一份。运行规则匹配可执行文件路径，避免一条进程名规则同时选中两份。相同路径的两个窗口仍共用开关。
- **想知道开关到底有没有生效。** 点仪表盘看当前观察到的路线和延迟，再用「应用诊断」查连接数。旧连接没换路线时，可以只重连这个应用。确认后程序会再核对连接，保留诊断后新建的连接。

**实测发生了什么？** 同一个测试进程向同一个本机地址发送 `PING`。选中时收到 `VIA_PROXY`，取消选择后收到 `VIA_DIRECT`，重新选中并把组内节点换为 B 后收到 `VIA_PROXY_B`。重新加载规则后仍然是 B。测试用了独立 Mihomo 和本机模拟端点，关闭了 TUN。[查看步骤、故障恢复结果和测试边界](docs/routing-check.md)

### 哪种工具更适合你的用法？

| 你的需求 | 建议从这里开始 |
| --- | --- |
| 固定让一两个程序走代理，其他网站继续按订阅分流 | 在 [Mihomo 原生规则](https://wiki.metacubex.one/config/rules/) 中加入 `PROCESS-PATH` 或 `PROCESS-NAME`，保留后面的分流规则。熟悉 YAML 就够用。 |
| 想在界面里给应用选「代理、直连、由 Clash 决定」，并长期保留例外 | [ProxyPanel](https://github.com/jtl520/ProxyPanel) 支持这三种选择，其 v1.1.0 文档要求在应用设置时退出并重启 Clash Verge。 |
| 想让不同软件固定走不同节点，或按网站选线路 | [proxy-router](https://github.com/RickLisfdsdf/proxy-router) 支持软件和网站规则，通过 Clash Verge 全局扩展脚本持久化。 |
| 已有可用节点，常临时切换哪几个应用走代理，用完要回到原规则 | **AppProxySwitch** 用托盘预设切换，只改内核运行配置，不写订阅文件或全局扩展脚本。代价是接管时其余应用统一默认直连。 |

以上比较依据各项目公开说明和实现，未进行跨项目性能测试。

<a id="start"></a>

## 如何让指定应用走代理，其余直连？

1. **先验证 Clash。** 使用 Windows 10 1809 及以上或 Windows 11 x64。另行安装 [Clash Verge Rev](https://github.com/clash-verge-rev/clash-verge-rev)，确认节点可用，启用服务模式和 TUN 自动路由。保留一个兼容的 Mihomo 内核实例。安装 Clash 服务可能需要管理员权限。如果平时一开 TUN 就断网，请先解决路由冲突。
2. **安装。** 从 [Releases](https://github.com/Tpare123/AppProxySwitch/releases/latest) 取 Windows 安装包和 `SHA256SUMS.txt`。安装包未签名。可在下载目录运行下面的命令，与清单核对文件是否一致。应用按当前用户安装。

   ```powershell
   Get-FileHash .\AppProxySwitch-1.0.3-win64-Setup.exe -Algorithm SHA256
   ```

3. **先选好，再接管。** 打开 Codex 和 Edge，启动本工具。看「环境检查」和「共用代理组」。只开启 Codex，确认列表里其他依赖代理的软件也已按需选择。点「保存当前」，命名为「只写代码」。
4. **点「开始接管」。** 工具切到规则模式并启用 TUN。开始接管会断开 Clash 管理的已有业务连接，其他应用也可能需要重连。请避开通话、下载和重要会话。
5. **验证并保存第二套。** 分别让两个应用发起新请求，点「应用诊断」逐个查看。再打开 Edge 开关，点「保存当前」取新名称「边写边查」。右键托盘图标，切回「只写代码」，刷新 Edge 再检查。
6. **决定是否继续接管。** 关窗口会缩到托盘。点「一键恢复原状」保留开关选择并停止接管。要完全关闭，点「恢复并退出」。

## 怎么确认应用走的是代理还是直连？

| 看哪里 | 能回答什么 | 容易误判的地方 |
| --- | --- | --- |
| 应用右侧的开关 | 接管时打算怎么分流 | 预览时切换只保存选择。 |
| 每行的仪表盘 | 此刻可按路径匹配的连接走哪条路线，路线到测试站点的延迟是多少 | 毫秒数由 Clash 测得，不能代表应用自身请求的耗时。多条线路可能显示「混合路线」。 |
| 「应用诊断」 | 系统代理、TUN、Clash 模式，以及该应用在 Clash 中可确认的代理、直连和未确认连接数 | 短连接可能已经结束。受保护进程、共享辅助进程、应用自带代理及部分 UDP 流量可能无法准确归属。 |

**「未观察到连接」能说明应用在直连吗？** 不能。先在目标应用中刷新页面或发起请求，再检查。看到一条代理连接也不能证明应用的全部流量都走代理。

**切换后还在用旧连接怎么办？** 在「应用诊断」中选择目标，若有可重连的连接，点「重连此应用」。确认后仅断开两次检查均匹配的旧连接。应用可能需要手动重试。接管期间单独拨动开关也会断开该应用已识别的旧连接。

## 常见问题

### 系统代理已经开了，为什么还需要 TUN？

Windows 系统代理由应用自行决定是否使用。AppProxySwitch 接管时启用 TUN 自动路由，让不读取系统代理的程序也有机会被 Mihomo 识别。Edge 即使连到了 Clash 本地端口，最终仍可能由 Clash 直连出站。判断路线时要看出站连接。

### 只想给某个程序开代理，需要自己写 YAML 吗？

不需要。运行中的前台应用会自动列出。找不到时可勾选「显示后台进程」。批量操作只影响当前筛选范围。工具用 [`PROCESS-PATH` 和 `MATCH,DIRECT`](src/core.py) 生成运行规则，通过本机命名管道交给 Mihomo。流量即使进入 TUN，也可能由内核直连出站。

### 为什么代理开关打开了，国内网站也走代理？

接管时采用进程分流，同一应用中不同网站共用该应用的路线。需要保留按域名或地区分流时，请恢复原状，继续使用 Clash 自身规则。请勿依赖本工具阻止所有未代理流量。

### Clash 换节点或者切订阅后怎么办？

节点在 Clash 里切换。工具优先使用选定的共用组，自动识别时会查看订阅末尾的 `MATCH` 规则。多个组无法确定时，请手动选择并检查「当前路线」。预设保存的是应用组合。

### 能直接在托盘操作吗？怎么更新预设？

右键托盘即可切换。未接管时只更新选择。要修改原预设，选中它、调整开关，点「覆盖当前预设」核对应用增减，默认选「否」。「管理预设」可拖动排序、改名和编辑。确认删除立即生效，取消编辑不会撤销删除，也不会改变当前开关。

### 断网或异常退出怎么办？

能打开面板时先点「一键恢复原状」。持续联网检查失败或主进程异常退出时，程序会尝试恢复。恢复时读取当前磁盘配置，恢复接管前的模式、TUN 和进程识别设置。若未成功，请启动原 Clash 内核、确认原配置可用并重开本工具。保留 `recovery.json` 供重试。检查其他 VPN、虚拟网卡和路由冲突。[恢复实现](src/controller.py) · [守护进程](src/main.py)

## 数据、隐私与更新

- **数据位置**　可在「环境检查 → 数据位置」打开、迁移或恢复默认目录。优先使用非系统盘程序旁的「用户数据」，其次是非系统固定盘的 AppProxySwitch 目录，最后才用本地应用数据目录。迁移会复制、校验并退出，重开生效。旧副本保留供回退。请保留 `%LOCALAPPDATA%\AppProxySwitch` 中的位置索引和接管期间的恢复记录。
- **联网范围**　偏好和预设保存在本机，无需注册。测速和联网检查可能访问百度、Microsoft 或 Google gstatic。手动检查更新会访问 GitHub API，不上传应用列表或代理配置。对方能看到出口 IP。[隐私与许可](docs/隐私与许可.txt)
- **更新**　右上角 GitHub 图标 →「检查更新」查看正式版。恢复并退出后再安装。升级和卸载保留本地设置。[更新界面示例](docs/about.png) · [更新日志](CHANGELOG.md) · [使用说明](docs/使用说明.md)

## 开发与反馈

[构建和测试](docs/BUILD.md) · [分流验证](docs/routing-check.md) · [个人软件目录](https://tpare123.github.io/#daily)

欢迎给项目点 Star，或[报告问题、建议功能](https://github.com/Tpare123/AppProxySwitch/issues/new/choose)。复现问题时请附软件版本、系统、操作和预期结果。请勿公开账号、订阅、令牌、完整日志、个人路径或敏感安全细节。欢迎附测试的 PR。

制作人及维护者 **Tpare123**，使用 OpenAI Codex 辅助开发。感谢 Clash Verge Rev、Mihomo、Qt 和 Python 社区。[MIT](LICENSE) · [第三方许可](licenses/) · [GitHub 图标来源](https://github.com/primer/octicons/blob/29e4a4b83fd280f6bb05ac903e5ea36aa80001b7/icons/mark-github-24.svg)
