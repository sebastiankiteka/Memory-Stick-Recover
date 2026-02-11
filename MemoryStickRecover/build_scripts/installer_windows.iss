; Inno Setup Script for Memory Stick Recovery Utility
; This script creates a Windows installer with Start Menu and Desktop shortcuts

[Setup]
AppName=Memory Stick Recovery Utility
AppVersion=1.0.0
AppPublisher=Memory Stick Recovery
AppPublisherURL=https://github.com/yourusername/MemoryStickRecover
AppSupportURL=https://github.com/yourusername/MemoryStickRecover
AppUpdatesURL=https://github.com/yourusername/MemoryStickRecover
DefaultDirName={autopf}\MemoryStickRecover
DefaultGroupName=Memory Stick Recovery Utility
AllowNoIcons=yes
LicenseFile=
OutputDir=dist
OutputBaseFilename=MemoryStickRecover_Setup
SetupIconFile=
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 6.1; Check: not IsAdminInstallMode

[Files]
Source: "dist\MemoryStickRecover\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Note: Don't use "Flags: ignoreversion" on any shared system files

[Icons]
Name: "{group}\Memory Stick Recovery Utility"; Filename: "{app}\MemoryStickRecover.exe"
Name: "{group}\{cm:UninstallProgram,Memory Stick Recovery Utility}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Memory Stick Recovery Utility"; Filename: "{app}\MemoryStickRecover.exe"; Tasks: desktopicon
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\Memory Stick Recovery Utility"; Filename: "{app}\MemoryStickRecover.exe"; Tasks: quicklaunchicon

[Run]
Filename: "{app}\MemoryStickRecover.exe"; Description: "{cm:LaunchProgram,Memory Stick Recovery Utility}"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
begin
  Result := True;
end;

