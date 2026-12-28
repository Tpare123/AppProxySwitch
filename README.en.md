[简体中文](README.md) · [Software catalog](https://tpare123.github.io/en/#daily)

<img src="assets/app-route.png" alt="AppProxySwitch" width="76">

# AppProxySwitch

Choose which running Windows apps use Clash. Route an editor through a proxy while keeping your browser direct, then switch presets from the tray.

**Windows x64** · **v1.0.3** · [MIT](LICENSE) · Free · Chinese UI

[Latest Windows release](https://github.com/Tpare123/AppProxySwitch/releases/latest) · [Changelog](CHANGELOG.md) · [Issues](https://github.com/Tpare123/AppProxySwitch/issues)

![Preview with synthetic apps](docs/preview.png)

## Quick start

1. Use Windows 10 1809 or later or Windows 11 x64. Install [Clash Verge Rev](https://github.com/clash-verge-rev/clash-verge-rev) separately with Mihomo, service mode and TUN auto-routing. Verify your own proxy first. No proxy service or subscription is included.
2. Download `AppProxySwitch-1.0.3-win64-Setup.exe` and `SHA256SUMS.txt`. The installer is unsigned. Compare `Get-FileHash .\AppProxySwitch-1.0.3-win64-Setup.exe -Algorithm SHA256` with the published hash. A match verifies file consistency only. Installation is per-user. Installing the Clash service may require administrator rights.
3. Check the environment and shared group, enable the apps you want and click **开始接管**. TUN and process-path rules temporarily replace subscription routing. **Unselected apps default to direct.** Changing rules can interrupt connections.
4. Trigger a request and open **应用诊断** to inspect live connections. **一键恢复原状** restores routing. Closing the window keeps the app in the tray. Choose **恢复并退出** to restore and exit.

## Everyday use

- Different installations are grouped by executable path. Enable **显示后台进程** for background apps. Shared helpers, protected processes, built-in proxies, short connections and some UDP traffic can limit attribution. No matches do not establish direct routing. Reconnecting requires confirmation.
- Change the node in Clash. Save your selected apps as presets and switch via the tray menu.
- If connectivity fails, restore routing and check Clash service and TUN settings. A guardian attempts recovery after a crash. Restart the original core and reopen the app if recovery fails. Avoid overlapping VPNs.
- Select a preset on the panel or tray, edit switches and use **覆盖当前预设** to overwrite it. Review the target and changes before confirming. The default is No. Use **保存当前** with a new name to keep both versions.
- Confirming deletion removes a preset immediately, even if you cancel or close the manager. Other edits still require Save. Current routing stays unchanged.
- Click the GitHub icon and **检查更新** for stable releases. Restore and exit before upgrading manually. Upgrades and uninstall retain settings.

<img src="docs/about.png" width="420" alt="Project links and manual update check">

## Privacy and development

Preferences, executable paths and recovery records stay in the local AppProxySwitch data directory. Diagnostics read local connections. Latency tests and network health checks may contact Baidu, Microsoft or Google gstatic. Manual update checks contact the public GitHub API without sending app lists or proxy settings. These services see your outbound IP. Never post credentials, subscriptions, raw logs or sensitive security details in public issues. [Privacy and notices in Chinese](docs/隐私与许可.txt).

[Build and test](docs/BUILD.md). Verified on Windows 11 x64. Windows 10 and other network drivers, subscriptions and core versions require further testing.

Created and maintained by **Tpare123** with assistance from OpenAI Codex. Thanks to Clash Verge Rev, Mihomo, Qt and Python. [MIT](LICENSE) · [Third-party licenses](licenses/) · [GitHub mark](https://github.com/primer/octicons/blob/29e4a4b83fd280f6bb05ac903e5ea36aa80001b7/icons/mark-github-24.svg).

Stars, [issues](https://github.com/Tpare123/AppProxySwitch/issues) and pull requests with tests are welcome.

## Data location

Use 环境检查 → 数据位置 to open, change or reset the data folder. A fresh private folder is created beside the executable on a writable non-system fixed drive, otherwise on another fixed data drive or finally in LocalAppData. Verified migration exits the app and keeps the original. Reopen to use the new copy. Older versions read the old copy. Keep location.json and the temporary takeover journal recovery.json in %LOCALAPPDATA%\AppProxySwitch for recovery and installer checks.
