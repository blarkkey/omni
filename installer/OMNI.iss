; OMNI — script d'installation Inno Setup
; Construire avec : .\tools\build_installer.ps1

#define MyAppName "OMNI"
#define MyAppVersion "1.5.0"
#define MyAppPublisher "OMNI"
#define MyAppExeName "OMNI.exe"
#define MyAppId "{{8E2C0B0A-6C1D-4C7B-9F6A-3A2F6A1D9B21}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=OMNI-Setup-{#MyAppVersion}
SetupIconFile=..\omni.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DirExistsWarning=no
UsePreviousAppDir=yes
CloseApplications=yes
RestartApplications=no
AppMutex=OMNI.Launcher.SingleInstance
VersionInfoVersion=1.5.0.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Installation de {#MyAppName}
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion=1.5.0.0

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le Bureau"; GroupDescription: "Raccourcis :"; Flags: checkedonce
Name: "autostart"; Description: "Lancer OMNI au démarrage de Windows"; GroupDescription: "Options :"; Flags: unchecked

[Files]
Source: "..\OMNI.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\OMNI-Server.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\app.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\OMNI.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\omni.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme
Source: "..\DISCORD.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Microsoft.Web.WebView2.Core.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Microsoft.Web.WebView2.WinForms.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\WebView2Loader.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\ui\*"; DestDir: "{app}\ui"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\tools\browse.ps1"; DestDir: "{app}\tools"; Flags: ignoreversion
Source: "..\tools\browse_images.ps1"; DestDir: "{app}\tools"; Flags: ignoreversion
Source: "..\tools\create_shortcut.ps1"; DestDir: "{app}\tools"; Flags: ignoreversion
Source: "..\tools\extract_icons.ps1"; DestDir: "{app}\tools"; Flags: ignoreversion
Source: "..\tools\media.ps1"; DestDir: "{app}\tools"; Flags: ignoreversion
Source: "..\vendor\webview2\*"; DestDir: "{app}\vendor\webview2"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\omni.ico"
Name: "{group}\Désinstaller {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\omni.ico"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "OMNI"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Lancer {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\cache"
Type: filesandordirs; Name: "{app}\logs"

[Code]
const
  WebView2Client = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  WebView2Url = 'https://go.microsoft.com/fwlink/p/?LinkId=2124703';

function WebView2Installed(): Boolean;
var
  Version: String;
begin
  Result :=
    RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\' + WebView2Client, 'pv', Version) or
    RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + WebView2Client, 'pv', Version) or
    RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\' + WebView2Client, 'pv', Version);
end;

function InitializeSetup(): Boolean;
var
  ErrorCode: Integer;
begin
  Result := True;
  if not WebView2Installed() then
  begin
    if MsgBox('OMNI utilise Microsoft Edge WebView2 pour afficher son interface.' + #13#10#13#10 +
              'Le runtime WebView2 ne semble pas installé. Veux-tu ouvrir la page de téléchargement ?' + #13#10#13#10 +
              'Tu peux continuer l''installation, mais OMNI ne démarrera pas tant que WebView2 sera absent.',
              mbConfirmation, MB_YESNO) = IDYES then
    begin
      ShellExec('open', WebView2Url, '', '', SW_SHOWNORMAL, ewNoWait, ErrorCode);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'OMNI');
  end;
end;
