param([string]$Iscc = 'ISCC.exe')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
if (Test-Path 'dist\AppProxySwitch') {throw 'Use a clean checkout without a previous dist/AppProxySwitch.'}
$env:PYTHONPATH=(Resolve-Path src).Path
$version = python -B -c "from updates import VERSION; print(VERSION)"
if ($LASTEXITCODE -ne 0 -or !(Select-String -Path scripts/setup.iss -SimpleMatch "AppVersion=$version" -Quiet)) {throw 'Version mismatch'}
python -B -m PyInstaller --noconfirm scripts/AppProxySwitch.spec
if ($LASTEXITCODE -ne 0) {throw 'PyInstaller failed'}
$bundle='dist\AppProxySwitch'
Copy-Item -LiteralPath 'docs\使用说明.md','docs\隐私与许可.txt','LICENSE' -Destination $bundle
Copy-Item -LiteralPath 'assets\app.ico' -Destination "$bundle\app-route-v2.ico"
Copy-Item -LiteralPath 'licenses' -Destination $bundle -Recurse
& $Iscc /Qp scripts/setup.iss
if ($LASTEXITCODE -ne 0) {throw 'Installer build failed'}
$installer="AppProxySwitch-$version-win64-Setup.exe"
$hash=(Get-FileHash -LiteralPath "out\$installer" -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath 'out\SHA256SUMS.txt' -Value "$hash  $installer" -Encoding ascii
