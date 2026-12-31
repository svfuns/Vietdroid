; Script Inno Setup 6 đóng gói VietDroid cho Windows x64
; Bản quyền © 2026 Vietdroid.com

#ifndef MyAppVersion
  #define MyAppVersion "1.23.12.12.16.01"
#endif
#ifndef MyAppWinVersion
  #define MyAppWinVersion "1.23.12.12"
#endif

#define MyAppName "VietDroid"
#define MyAppPublisher "Vietdroid.com"
#define MyAppURL "https://vietdroid.com"
#define MyAppCopyright "© 2026 Vietdroid.com"
#define MyAppExeName "VietDroid.exe"

[Setup]
AppId={{7E4A6D21-9C3B-4F8A-B62E-81C4D9E2026A}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
AppCopyright={#MyAppCopyright}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=LICENSE_VI.txt
OutputDir=..
OutputBaseFilename=VietDroid-Setup
SetupIconFile=..\VietDroid.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
Compression=lzma2/max
SolidCompression=no
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#MyAppWinVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Trình cài đặt VietDroid cho Windows
VersionInfoCopyright={#MyAppCopyright}
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}

[Languages]
Name: "vietnamese"; MessagesFile: "compiler:Default.isl,Vietnamese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\.installer-build\dist\VietDroid\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "VietDroid - Trình quản lý máy ảo Android 14 & 16 ({#MyAppCopyright})"
Name: "{autoprograms}\{#MyAppName}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"; Comment: "Gỡ cài đặt VietDroid"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "VietDroid - Trình quản lý máy ảo Android 14 & 16 ({#MyAppCopyright})"

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--auto-setup"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#MyAppExeName}"; Parameters: "--auto-setup"; Flags: nowait skipifnotsilent; Check: ShouldLaunchAfterSilentUpdate

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  { Close running VietDroid.exe ONLY (never use /T, which would kill this installer when launched by VietDroid auto-update!) }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM VietDroid.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(450);
  Result := '';
end;

function ShouldLaunchAfterSilentUpdate: Boolean;
begin
  Result := ExpandConstant('{param:LAUNCHAFTERUPDATE|0}') <> '0';
  if not Result then
    Result := Pos('/LAUNCHAFTERUPDATE', Uppercase(GetCmdTail)) > 0;
end;
