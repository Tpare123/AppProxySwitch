[Setup]
AppId={{F92AA68A-8E9F-4ED2-A70C-577D3C5FA711}
AppName=应用代理开关
AppVersion=1.0.3
AppVerName=应用代理开关 v1.0.3
VersionInfoVersion=1.0.3.0
DefaultDirName={localappdata}\Programs\AppProxySwitch
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\AppProxySwitch.exe
OutputDir=..\out
OutputBaseFilename=AppProxySwitch-1.0.3-win64-Setup
Compression=lzma2/fast
SolidCompression=yes
DisableProgramGroupPage=yes
WizardStyle=modern
CloseApplications=no
AppMutex=Local\CodexAppProxySwitch.Main.v1
[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"
Name: "startmenu"; Description: "创建开始菜单快捷方式"
[Files]
Source: "..\dist\AppProxySwitch\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userdesktop}\应用代理开关"; Filename: "{app}\AppProxySwitch.exe"; WorkingDir: "{app}"; AppUserModelID: "Tpare123.AppProxySwitch"; Tasks: desktopicon
Name: "{userprograms}\应用代理开关"; Filename: "{app}\AppProxySwitch.exe"; WorkingDir: "{app}"; AppUserModelID: "Tpare123.AppProxySwitch"; Tasks: startmenu
[Code]
function CanChange: Boolean;
begin
  Result := not FileExists(ExpandConstant('{localappdata}\AppProxySwitch\recovery.json')) and not CheckForMutexes('Local\CodexAppProxySwitch.Main.v1');
  if not Result then SuppressibleMsgBox('请先在应用代理开关中恢复并退出，再进行安装或卸载。', mbError, MB_OK, IDOK);
end;
function InitializeSetup(): Boolean;
begin
  Result := CanChange;
end;
function InitializeUninstall(): Boolean;
begin
  Result := CanChange;
end;
