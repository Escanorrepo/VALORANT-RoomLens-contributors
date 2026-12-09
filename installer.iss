; RoomLens installer script (Inno Setup 6)
; Build:  & "D:\InnoSetup7\ISCC.exe" installer.iss
; Output: release\RoomLens-1.1.3-setup.exe
;
; 说明：走 per-user 安装（{localappdata}\Programs\RoomLens），不需要管理员权限，
; 与绿色版 zip 行为一致；卸载项写在 HKCU。

#define AppName "RoomLens"
#define AppVersion "1.1.3"
#define AppPublisher "Escanorrepo"
#define AppURL "https://github.com/Escanorrepo/VALORANT-RoomLens-contributors"
#define AppExe "RoomLens.exe"

[Setup]
AppId={{8F2C1B6A-4D7E-4A93-9C31-2B5E7F0D6A14}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}/releases
DefaultDirName={localappdata}\Programs\RoomLens
DefaultGroupName={#AppName}
AppMutex=RoomLensRunning
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=release
OutputBaseFilename=RoomLens-{#AppVersion}-setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
InfoBeforeFile=installer_notice.txt
LicenseFile=LICENSE
VersionInfoVersion={#AppVersion}.0
VersionInfoProductName={#AppName}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} Setup

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加图标："; Flags: unchecked

[Files]
Source: "dist\RoomLens\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "立即运行 {#AppName}"; Flags: nowait postinstall

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
