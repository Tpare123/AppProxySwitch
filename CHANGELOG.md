# v1.0.3

- 用户数据优先存入非系统盘程序目录。环境检查中可打开、迁移或恢复默认位置。保留旧数据和独立应急恢复记录。
- Per-user storage with verified migration, folder selection and a separate recovery journal.

# v1.0.2

首页新增“覆盖当前预设”。调整开关后仍记住从面板或托盘选中的预设，确认前展示预设名称和应用变化。默认取消，确认后保留预设名称和顺序。

Overwrite the selected preset directly from the panel. Switch edits retain the original selection from the panel or tray. Review the target and changed apps before confirming. No is the default. The preset name and order are preserved.

# v1.0.1

确认删除预设后立即保存删除结果，并刷新首页和托盘。关闭管理窗口不会恢复已删除的预设。其他未保存的编辑和当前代理开关保持不变。写入失败时保留预设并提示。

Confirmed deletions persist immediately and refresh the panel and tray. Closing the manager no longer restores deleted presets. Other draft edits and current routing are unaffected. Failed writes keep the preset available and show an error.

# v1.0.0

首个公开正式版。提供按运行应用分流、预设和托盘切换、连接诊断、指定应用重连、异常恢复及手动检查稳定版更新。Windows x64 安装包未签名。升级前恢复并退出，保留本地偏好。需要回退时先恢复并退出，卸载后安装手头可信的兼容旧版本。此为首次公开发布，仓库没有更早的安装包。

First public stable release. Includes per-app routing, presets, tray switching, diagnostics, selective reconnect, recovery and manual stable update checks. Unsigned Windows x64 installer. Restore and exit before upgrading. Settings are retained. To roll back, restore and exit, uninstall and use a trusted compatible previous build if you have one. No earlier public installer is hosted here.
