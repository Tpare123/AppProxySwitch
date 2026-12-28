[中文首页](../README.md) · [English guide](../README.en.md) · [v1.0.3](https://github.com/Tpare123/AppProxySwitch/releases/tag/v1.0.3)

# 如何验证按应用分流 · Checking per-app routing

**同一进程、同一目的地址，改变选择后，谁收到了请求？** 这里让本机的三个模拟端点各自返回一个标记。断言直接检查收到的字节，再对照应用诊断和内核连接记录。

**Same process, same destination. Which endpoint received the request?** Each local test endpoint replies with a distinct marker. The test checks the bytes received separately from the connection data used by diagnostics.

## 测试条件 · Setup

- Windows 11 x64 · CPython 3.12.3 · Mihomo Meta v1.19.35 · [AppProxySwitch v1.0.3 test source](https://github.com/Tpare123/AppProxySwitch/blob/v1.0.3/scripts/verify_isolated.py)
- 单独启动 Mihomo，使用临时配置和独立命名管道。Python 进程通过内核的本地混合端口请求连接一个回环 TCP 服务，发送 `PING`。两个简化的 SOCKS5 服务模拟节点 A 和 B。测试显式关闭 TUN。
- A Python process sends `PING` through a separate Mihomo instance using HTTP CONNECT to a loopback TCP server. Two SOCKS5 stand-ins represent nodes A and B. The core uses a temporary configuration, its own control pipe and **TUN off**.

## 路线变化 · Observed replies

| 操作 / Action | 实际收到 / Reply |
| --- | --- |
| 选中测试进程，使用 A / Select process with A | `VIA_PROXY` |
| 移出选择，断开旧连接后新建连接 / Deselect, close old session, reconnect | `VIA_DIRECT` |
| 重新选中 / Select again | `VIA_PROXY` |
| 同一组切到 B / Switch the same group to B | `VIA_PROXY_B` |
| 重新加载应用规则 / Reload process rules | `VIA_PROXY_B` |
| 改用指向 A 的另一组 / Choose another group pointing to A | `VIA_PROXY` |

[连接与切换断言 / Routing assertions](https://github.com/Tpare123/AppProxySwitch/blob/v1.0.3/scripts/verify_isolated.py#L73-L109)

### 主进程消失后 · Simulated owner exit

测试把原规则设为 `MATCH,AlternateMain`，指向 A。接管期间仅选中一个虚构的其他程序，测试进程得到 `VIA_DIRECT`。脚本创建临时恢复记录，结束专用的模拟父进程。守护进程恢复了原规则并清除恢复记录，测试进程下一次收到 `VIA_PROXY`。先前选到 B 的另一个组仍保留 B。

The original fallback routed through A. During the session only a different, fictional app was selected, so the test client received `VIA_DIRECT`. With a temporary journal in place, terminating a stand-in parent triggered the guardian. The original rule returned, the journal cleared, and the next reply was `VIA_PROXY`. The separate group previously switched to B retained B.

### 只重连旧连接 · Targeted reconnect

在进程识别关闭时，诊断通过本地 TCP 端点匹配测试进程。脚本先诊断，再新建一条连接，最后执行重连。旧连接关闭，诊断后新建的连接仍在。

With process lookup off, diagnostics matched the client via local TCP endpoints. A connection opened after the diagnostic snapshot survived the reconnect. The earlier matching connection closed.

[恢复和重连断言 / Recovery and reconnect assertions](https://github.com/Tpare123/AppProxySwitch/blob/v1.0.3/scripts/verify_isolated.py#L109-L140)

## 复现 · Reproduce

按 [构建与测试](BUILD.md) 准备依赖。在仓库根目录运行，设置 `MIHOMO_EXE` 为本机兼容内核的路径。无需启动主界面或导入订阅。

Follow [Build and test](BUILD.md) for dependencies. Run from the repository root. Replace the example path with a compatible Windows Mihomo executable. No GUI or subscription required.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
$env:MIHOMO_EXE = 'D:\Tools\mihomo.exe'
python -m unittest discover -s tests
python scripts/verify_isolated.py
Get-Content .\evidence\isolated-test.json
```

本次 98 项单元测试通过，独立内核报告的 22 个检查项全部为 `true`。报告只列检查结果，表中标记来自脚本实际比对的返回值。请勿上传原始日志。

All 98 unit tests passed and all 22 integration checks were `true`. The JSON contains checks, while the script compares the reply markers shown above. Keep raw logs private.

**边界 / Scope** — 该实验验证了路径规则、诊断、节点选择与恢复逻辑，未验证真实 TUN 驱动、Codex 或 Edge 的在线行为、任意订阅或所有 UDP 流量。Windows 10 尚未实机覆盖。

This run exercises process rules, diagnostics, node selection and recovery. It does not establish live TUN driver behavior, Codex or Edge service connectivity, compatibility with arbitrary subscriptions, or coverage of all UDP flows. Windows 10 was not tested on hardware.
