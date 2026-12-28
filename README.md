[English](README.en.md) · [个人软件目录](https://tpare123.github.io/#daily)

<img src="assets/app-route.png" alt="应用代理开关" width="76">

# 应用代理开关 · AppProxySwitch

在 Windows 上为运行中的应用选择代理或直连。让编辑器走 Clash，让浏览器直连，切换工作场景时从托盘换一套预设。

**Windows x64** · **v1.0.3** · [MIT](LICENSE) · 免费 · 中文界面

[下载最新安装包](https://github.com/Tpare123/AppProxySwitch/releases/latest) · [使用说明](docs/使用说明.md) · [更新日志](CHANGELOG.md) · [反馈问题](https://github.com/Tpare123/AppProxySwitch/issues)

![预览模式中的应用开关，演示数据](docs/preview.png)

## 开始使用

1. 准备 Windows 10 1809 及以上或 Windows 11 x64，另行安装 [Clash Verge Rev](https://github.com/clash-verge-rev/clash-verge-rev)，使用 Mihomo、服务模式和 TUN 自动路由。先确认节点可用。**不提供节点或订阅。**
2. 从 Releases 下载 `AppProxySwitch-1.0.3-win64-Setup.exe` 和 `SHA256SUMS.txt`。安装包未签名。在下载目录运行 `Get-FileHash .\AppProxySwitch-1.0.3-win64-Setup.exe -Algorithm SHA256` 并核对。摘要只能核对文件一致性。按当前用户安装，安装 Clash 服务可能需要管理员权限。
3. 打开应用，核对环境和共用代理组。打开所需应用的开关，点击“开始接管”。**未选应用默认直连**。接管期间使用 TUN 和运行时路径规则，原订阅分流规则暂时不生效。切换可能中断连接。
4. 在应用中发起请求，用“应用诊断”查看实际连接。用“一键恢复原状”结束接管。关窗口仅缩至托盘，要完全退出请选择“恢复并退出”。

## 常见问题

- **如何区分同名软件？** 按可执行文件路径分组，显示同名程序的目录。前台列表默认隐藏后台程序，可手动显示。共用子进程、受保护进程或自带代理会影响识别。
- **为什么切换后没有连接？** 请在应用中刷新，再检查。短连接和部分 UDP 流量可能无法归属。未匹配不能证明直连。重连需要另行确认。
- **如何换节点？** 在 Clash 切换当前共用组的节点。在本工具里保存不同开关组合，托盘右键切换即可。
- **遇到断网怎么办？** 先恢复原状，检查 Clash 服务和 TUN。异常退出会尝试恢复。若恢复失败，请启动原内核并重开工具。避免同时启用其他 VPN。
- **怎样覆盖当前预设？** 在首页或托盘选中预设，调整开关后点击“覆盖当前预设”。核对名称和新增、移除的应用后确认。默认选“否”。想保留原版时，请点“保存当前”并取新名称。
- **删除预设还要保存吗？** 确认删除后立即生效，取消或关闭窗口也不会恢复。其他编辑仍需保存。删除预设不会改变当前代理开关。
- **如何更新？** 右上角 GitHub 图标 → 检查更新。只查询公开正式版，确认后转到发布页。先恢复并退出，再运行新安装包。升级和卸载保留偏好。

<img src="docs/about.png" width="420" alt="GitHub 项目与手动检查更新">

## 隐私和开发

偏好和恢复记录仅保存在本机。测速、联网保护和手动检查更新会访问外部服务，详见[隐私与许可](docs/隐私与许可.txt)。请勿公开订阅、令牌、完整日志或未脱敏截图。敏感安全问题请勿在公开 Issue 中披露细节。

Windows 版构建及隔离测试见 [Build](docs/BUILD.md)。本次验证环境为 Windows 11 x64。Windows 10、不同订阅、虚拟网卡及内核组合仍需实机验证。

制作人及维护者 **Tpare123**，使用 OpenAI Codex 辅助开发。感谢 Clash Verge Rev、Mihomo、Qt 和 Python 社区。[项目许可](LICENSE) · [第三方许可](licenses/) · [GitHub 图标来源](https://github.com/primer/octicons/blob/29e4a4b83fd280f6bb05ac903e5ea36aa80001b7/icons/mark-github-24.svg)

如果它帮到了你，欢迎点一个 Star。欢迎[提交 Issue](https://github.com/Tpare123/AppProxySwitch/issues) 或附测试的 PR。

## 数据位置

在“环境检查 → 数据位置”查看、打开、更改或恢复默认位置。优先使用非系统盘程序目录下的“用户数据”，其次使用其他可写固定盘的 AppProxySwitch 目录，最后使用本地应用数据目录。迁移会新建独立目录，复制核验后退出，重新打开生效。原件保留，旧版只读取旧副本。%LOCALAPPDATA%\AppProxySwitch 保留 location.json 定位记录和接管期间的 recovery.json，供守护进程、安装与卸载安全检查使用。不要删除这些记录。
