; Inno Setup Installer Script for Yuva Sangrakshan Yojana (Desktop Edition)
; Compile with: "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\ysy-setup.iss

#define MyAppName "Yuva Sangrakshan Yojana"
#define MyAppVersion "7.0.0"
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
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; force: also closes `--mcp` copies of the exe started by Claude Code, which hold files but no mutex
CloseApplications=force
; v6.1.0: never replace files while the app or the scheduled headless hunt is running
AppMutex=Local\YuvaSangrakshanYojana_Desktop_Mutex,Local\YuvaSangrakshanYojana_HeadlessHunt
RestartApplications=no
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=..\dist
OutputBaseFilename=YuvaSangrakshanYojana-Setup-v7.0.0
SetupIconFile=..\desktop\ysy-logo.ico
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

; v7: say plainly that this is not a government scheme (the name sounds like one)
[Messages]
WelcomeLabel2=This will install [name/ver] on your computer.%n%nYuva Sangrakshan Yojana is a free, independent open-source project. It is not a government scheme and is not affiliated with any government body. It never asks you for money.%n%nIt is recommended that you close all other applications before continuing.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; v6.1.0: start each upgrade from a clean runtime folder (user data lives in %LOCALAPPDATA%\YuvaSangrakshanYojana, not here)
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\YuvaSangrakshanYojana\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
; v6.1.0 in-app update: the app runs Setup with /VERYSILENT /RESTARTAFTERUPDATE=1, then quits; reopen it afterwards
Filename: "{app}\{#MyAppExeName}"; Flags: nowait; Check: ShouldRestartAfterUpdate

[UninstallRun]
; Remove the daily hunt task so it never launches a deleted exe (task name kept for compatibility with older installs)
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /TN ""YuvaSangrakshanYojana_8AM_Hunt"" /F"; Flags: runhidden; RunOnceId: "RemoveDailyHuntTask"

[Code]
const
  YsyMutexes = 'Local\YuvaSangrakshanYojana_Desktop_Mutex,Local\YuvaSangrakshanYojana_HeadlessHunt';

function ShouldRestartAfterUpdate(): Boolean;
begin
  Result := WizardSilent() and (ExpandConstant('{param:RESTARTAFTERUPDATE|0}') = '1');
end;

function HasWebView2(): Boolean;
var
  Ver: string;
begin
  Result := False;
  if RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Ver) and (Ver <> '') then
    Result := True
  else if RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Ver) and (Ver <> '') then
    Result := True
  else if RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Ver) and (Ver <> '') then
    Result := True;
end;

function InitializeSetup(): Boolean;
var
  ErrCode: Integer;
  Waited: Integer;
begin
  Result := True;
  if ShouldRestartAfterUpdate() then
  begin
    // The app starts this installer and then quits; give it up to 60 s to release its mutex.
    Waited := 0;
    while CheckForMutexes(YsyMutexes) and (Waited < 60000) do
    begin
      Sleep(500);
      Waited := Waited + 500;
    end;
    if CheckForMutexes(YsyMutexes) then
    begin
      Log('YSY update: the app (or the scheduled hunt) is still running after 60 s; not installing.');
      Result := False;
      exit;
    end;
  end;
  if (not WizardSilent()) and (not HasWebView2()) then
  begin
    if MsgBox(
      'Microsoft Edge WebView2 Runtime was not detected on this PC. ' +
      'Yuva Sangrakshan Yojana needs WebView2 to display its desktop window.' + #13#10 + #13#10 +
      'Would you like to open Microsoft''s official WebView2 download page while continuing installation?',
      mbConfirmation, MB_YESNO) = IDYES then
    begin
      ShellExec('open', 'https://developer.microsoft.com/en-us/microsoft-edge/webview2/', '', '', SW_SHOWNORMAL, ewNoWait, ErrCode);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: string;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    // Always remove the Windows startup entry, even on silent uninstall, so it never points at a deleted exe
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'YuvaSangrakshanYojana');
    // v6: the morning-digest toast registers a per-user notification app ID; remove it too
    RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\AppUserModelId\in.ysy.desktop');
  end;
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent()) then
  begin
    DataDir := ExpandConstant('{localappdata}\YuvaSangrakshanYojana');
    if DirExists(DataDir) then
    begin
      if MsgBox(
        'Do you also want to delete your saved profile, resume, jobs database, and encrypted API keys in:' + #13#10 +
        DataDir + #13#10 + #13#10 +
        'Choose No (recommended) to keep your data for future installs.',
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(DataDir, True, True, True);
      end;
    end;
  end;
end;
