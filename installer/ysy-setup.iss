; Inno Setup Installer Script for Yuva Sangrakshan Yojana (Desktop Edition)
; Compile with: "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\ysy-setup.iss

#define MyAppName "Yuva Sangrakshan Yojana"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Yuva Sangrakshan Yojana"
#define MyAppExeName "YuvaSangrakshanYojana.exe"

[Setup]
AppId={{8D6E4E1B-9F2B-4E12-8A77-2A1E9D9F1001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\YuvaSangrakshanYojana
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=YuvaSangrakshanYojana-Setup-v1.0
SetupIconFile=..\desktop\ysy-logo.ico
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\YuvaSangrakshanYojana\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\desktop\ysy-logo.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\desktop\ysy-logo.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
