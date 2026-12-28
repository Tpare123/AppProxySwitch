[简体中文](README.md) · [Download for Windows](https://github.com/Tpare123/AppProxySwitch/releases/latest) · [Quick start](#start) · [Routing test](docs/routing-check.md) · [Feedback](https://github.com/Tpare123/AppProxySwitch/issues)

# <img src="assets/app-route.png" width="40" alt=""> AppProxySwitch · Per-app proxy for Windows and Clash Verge Rev

**Keep Codex on your proxy while Edge connects directly. Need the browser on the proxy for a while? Switch both apps together from the system tray.**

AppProxySwitch lists running apps and lets you save combinations of switches as presets. Keep choosing nodes in Clash. When a switch and a website seem to disagree, check which connections Mihomo actually attributed to the app.

**Windows 10/11 x64** · [v1.0.3](https://github.com/Tpare123/AppProxySwitch/releases/tag/v1.0.3) · [MIT](LICENSE) · Free and open source · Chinese UI · English walkthrough below

<img src="docs/app-presets.gif" width="830" alt="Enable Edge alongside Codex, save the Coding + research preset, then switch back to Coding from the tray menu.">

**14-second demo** · Recorded in v1.0.3 preview mode with sample app data. Switching presets saves your selection. Routing changes only after you click 开始接管 (start routing). [Full static view (v1.0.2)](docs/preview.png)

> **Check the routing model first.** You need Clash Verge Rev, Mihomo, working TUN routing and your own proxy service. While active, AppProxySwitch temporarily replaces the subscription’s routing rules. Selected apps share one proxy group. Unmatched traffic defaults to DIRECT.

## Two presets for the same workday

These are example presets you can create. The table shows how new connections should be routed while the tool is in control.

| Tray choice | Codex | Microsoft Edge | Unselected apps |
| --- | --- | --- | --- |
| Coding | Shared group | Direct | Direct |
| Coding + research | Shared group | Shared group | Direct |
| Restore original routing | Back to Clash | Back to Clash | Back to Clash |

The last row ends the session. Turning Edge off keeps the session active and requests direct routing for Edge. Restoring a previous Clash global configuration could put Edge back on the proxy.

## Why add another tool to Clash?

- **Switch a set of apps at once.** Choose from running programs, then recall a work or research preset from the tray. Change nodes in Clash without editing each preset.
- **Separate identically named executables.** You can distinguish two copies of `editor.exe` by install folder. Two windows running the same executable still share a switch.
- **Check the outcome.** Inspect live routes and latency, then look up the app’s connection counts. If old sessions stick around, request a reconnect for just that app. A second check protects connections opened after the first snapshot.

**What changed on the wire?** The same test process sent `PING` to the same local destination. It received `VIA_PROXY` when selected, `VIA_DIRECT` after removal and `VIA_PROXY_B` after re-enabling the process and picking node B. Reloading the rules kept B selected. This used a separate Mihomo core, local test endpoints and TUN disabled. [Reproduce the checks, including recovery](docs/routing-check.md).

### Which approach fits?

| What you need | Where to start |
| --- | --- |
| A few permanent exceptions alongside existing domain rules | Add `PROCESS-PATH` or `PROCESS-NAME` to [Mihomo rules](https://wiki.metacubex.one/config/rules/) and keep the rest of your rule set. |
| A GUI with persistent proxy, direct and follow-Clash choices | [ProxyPanel](https://github.com/jtl520/ProxyPanel) offers all three. Its v1.1.0 instructions call for exiting and restarting Clash Verge when applying changes. |
| Different nodes per app or routing by website | [proxy-router](https://github.com/RickLisfdsdf/proxy-router) supports app and website rules and persists them through the Clash Verge global extension script. |
| Temporary allowlist-style split tunneling with tray presets | **AppProxySwitch** updates the running core, leaving the subscription file and global extension script untouched. All unselected apps default to direct until you restore. |

Comparison based on project documentation and implementation. No cross-project performance benchmarks were run.

<a id="start"></a>

## Quick start with the Chinese interface

1. **Check Clash first.** Use Windows 10 (1809+) or Windows 11 on x64. Install [Clash Verge Rev](https://github.com/clash-verge-rev/clash-verge-rev), verify a working node, enable service mode and TUN auto-routing, and run one compatible Mihomo instance. Installing the Clash service may require administrator rights. Resolve any existing TUN connectivity problems first.
2. **Install for the current user.** Get the installer and `SHA256SUMS.txt` from [Releases](https://github.com/Tpare123/AppProxySwitch/releases/latest). The installer is unsigned. Run the command below in your download directory and compare the hash with the matching entry to check file consistency.

   ```powershell
   Get-FileHash .\AppProxySwitch-1.0.3-win64-Setup.exe -Algorithm SHA256
   ```

3. **Preview your choices.** Open Codex and Edge. In AppProxySwitch, review **环境检查** (environment check) and **共用代理组** (shared group). Select Codex. Check that any other apps that depend on the proxy are selected too. Use **保存当前** (save current) to create “Coding”.
4. **Click 开始接管** (start routing). The tool switches Mihomo to rule mode and enables TUN. Starting can close existing connections across apps managed by Clash. Avoid doing this during calls, downloads or important sessions.
5. **Verify and save a second preset.** Trigger new requests in each app, then use **应用诊断** (app diagnostics) to check them separately. Enable Edge and save as “Coding + research”. Right-click the tray icon, switch back to “Coding”, refresh Edge and check again.
6. **Finish on your terms.** Closing the window minimizes to the tray. **一键恢复原状** (restore) ends the session and keeps your choices. **恢复并退出** (restore and quit) closes the program after restoration.

## How do I tell if an app is using the proxy?

| Control | What it shows | What to watch for |
| --- | --- | --- |
| App switch | Intended routing during a session | Changes in preview only save choices. |
| Speedometer next to an app | Routes observed by executable path and latency to a test site | Mihomo measures the route. Your app’s request can take a different amount of time. Mixed routes may appear. |
| 应用诊断 (app diagnostics) | System proxy, TUN, Clash mode, and counts of proxy, direct and unconfirmed connections attributed to the app | Short sessions, shared helpers, protected processes, embedded proxies and some UDP traffic may be hard to attribute. |

**Does “未观察到连接” mean direct?** No. Make a fresh request and check again. A single observed proxy connection also says nothing about the rest of the app’s traffic.

**Still using an old connection?** When diagnostics find matching sessions, choose **重连此应用** (reconnect this app). After confirmation, only connection IDs that still match both snapshots are closed. Retry in the app if needed. During a session, flipping a single switch also closes identified old connections for that app.

## Frequently asked questions

### Why use TUN when the Windows system proxy is already on?

Apps can ignore Windows proxy settings. TUN auto-routing lets Mihomo see traffic from more apps. Even when Edge connects to a local Clash port, Clash can still send that request directly. Check the outbound route.

### Do I have to edit YAML?

No. Pick a running app or check **显示后台进程** to include background processes. Bulk controls affect only filtered results. AppProxySwitch sends [`PROCESS-PATH` rules with a `MATCH,DIRECT` fallback](src/core.py) to Mihomo via a local named pipe. A connection can enter TUN and still leave the core directly.

### Can I proxy only certain sites in one browser?

The switch applies to the application. For per-domain or regional routing, restore your regular Clash rules. AppProxySwitch does not guarantee that all traffic stays on a proxy.

### What happens when I change nodes or subscriptions?

Change nodes in Clash. The tool prefers your chosen group and looks for a trailing `MATCH` rule during auto-detection. If the choice is ambiguous, select the shared group manually and check **当前路线** (current route). Presets store app selections.

### How do I change a tray preset?

Right-click the tray icon to switch. Before starting a session this only updates the selection. Select a preset, adjust switches and click **覆盖当前预设** (overwrite). Review the changes before confirming. The default is No. **管理预设** (manage presets) lets you rename, reorder and edit. Confirmed deletions take effect immediately and leave current switches unchanged.

### What if connectivity fails or the process exits unexpectedly?

Use **一键恢复原状** if the panel is available. Persistent connectivity failures trigger a recovery attempt. A guardian also attempts recovery after a crash. Recovery loads the current on-disk configuration and restores the previous mode, TUN and process detection settings. If it fails, start the original core, check the original configuration and reopen AppProxySwitch. Keep `recovery.json` for retries. Check for competing VPNs and routing conflicts. [Restore logic](src/controller.py) · [Guardian](src/main.py)

## Storage, privacy and updates

- **Local files.** Open **环境检查 → 数据位置** to view, move or reset storage. The app prefers a private folder beside the executable on a writable non-system fixed drive, then a dedicated AppProxySwitch folder on another data drive, then LocalAppData. Migration verifies the copy and exits. Reopen to use the new copy. The original remains available for rollback. Keep the location index and temporary recovery journal in `%LOCALAPPDATA%\AppProxySwitch`.
- **Network access.** No account required. Preferences and presets stay local. Latency and health checks may contact Baidu, Microsoft or Google gstatic. Manual update checks query the GitHub API without sending app lists or proxy settings. These services see your outbound IP. [Privacy and notices in Chinese](docs/隐私与许可.txt).
- **Updates.** Click the GitHub icon and **检查更新** (check for updates) for stable releases. Restore and quit before installing. Upgrades and uninstall retain local settings. [Example dialog](docs/about.png) · [Changelog](CHANGELOG.md) · [Chinese manual](docs/使用说明.md)

## Development and feedback

[Build and test](docs/BUILD.md) · [Routing checks](docs/routing-check.md) · [Software catalog](https://tpare123.github.io/en/#daily)

Stars, [bug reports, feature requests](https://github.com/Tpare123/AppProxySwitch/issues/new/choose) and pull requests with tests are welcome. Include versions, steps and expected behavior. Keep credentials, subscription URLs, personal paths, raw logs and sensitive security details out of public issues.

Created and maintained by **Tpare123** with assistance from OpenAI Codex. Thanks to Clash Verge Rev, Mihomo, Qt and Python. [MIT](LICENSE) · [Third-party licenses](licenses/) · [GitHub mark](https://github.com/primer/octicons/blob/29e4a4b83fd280f6bb05ac903e5ea36aa80001b7/icons/mark-github-24.svg).
