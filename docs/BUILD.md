# 构建与测试 / Build and test

使用全新目录、Windows x64、官方 CPython 3.12 x64 和 Inno Setup 6。将 ISCC.exe 加入 PATH 或传入 -Iscc。打包依赖来自当前解释器安装目录，避免混入其他应用的 Qt DLL。

Use a clean checkout, Windows x64, official CPython 3.12 x64 and Inno Setup 6. Use a dedicated Python installation with its DLLs under the same prefix. Put ISCC.exe on PATH or pass -Iscc. Run in PowerShell from the repository root.

```powershell
python -m pip install -r requirements.txt
$env:PYTHONPATH = (Resolve-Path src).Path
python -m unittest discover -s tests
python src/main.py
# Exit before packaging
.\scripts\build.ps1
```

可选独立内核测试。设置 MIHOMO_EXE 为兼容的 Windows Mihomo 程序的绝对路径，再运行下列命令。使用临时配置、本机回环和独立命名管道，禁用 TUN。测试结果写入忽略的 evidence 目录。

For optional integration tests set MIHOMO_EXE to the absolute path of a compatible Windows Mihomo executable. This uses loopback endpoints, temporary configuration, a separate pipe and disabled TUN. Test logs go to the ignored evidence directory.

```powershell
python scripts/verify_isolated.py
```

安装包和 SHA256SUMS.txt 位于 out。构建前核对 src/updates.py、scripts/setup.iss 及 scripts/version.txt。不要把本机配置、日志或完整构建目录提交到仓库。

Find the installer and SHA256SUMS.txt in out. Keep the app version, installer and Windows resource in sync. Exclude personal data, logs and build outputs from commits.
