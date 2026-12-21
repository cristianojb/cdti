#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif
[Setup]
#ifdef IsolatedTest
AppId={{7198159A-A56C-448C-9428-0689935E93E8}
#else
AppId={{557D0D92-8BDA-4B67-A9F2-E26C548949EF}
#endif
AppName=CDTI
AppVersion={#AppVersion}
AppPublisher=CDTI
AppPublisherURL=https://github.com/cristianojb/cdti
DefaultDirName={autopf}\CDTI
DefaultGroupName=CDTI
OutputDir=..\..\dist\release
#ifdef IsolatedTest
OutputBaseFilename=CDTI-Teste-Isolado
#else
OutputBaseFilename=CDTI-Instalador-{#AppVersion}-windows-x64
#endif
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
#ifdef IsolatedTest
PrivilegesRequired=lowest
#else
PrivilegesRequired=admin
#endif
WizardStyle=modern
UninstallDisplayIcon={app}\CDTI-Servidor.exe
CloseApplications=no
DisableProgramGroupPage=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Files]
Source: "..\..\dist\CDTI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "manage-install.ps1"; Flags: dontcopy
Source: "manage-install.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\docs\INSTALADOR-WINDOWS.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\docs\AUTENTICACAO-POR-ABA.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
#ifndef IsolatedTest
Name: "{group}\Abrir CDTI"; Filename: "{app}\CDTI-Servidor.exe"; Parameters: "--open"
Name: "{group}\Desinstalar CDTI"; Filename: "{uninstallexe}"
Name: "{autodesktop}\CDTI"; Filename: "{app}\CDTI-Servidor.exe"; Parameters: "--open"
#endif

[Code]
function Manage(const Script: String; const Mode: String): Boolean;
var ResultCode: Integer;
begin
  Result := Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + Script + '" -Mode ' + Mode + ' -InstallDir "' + ExpandConstant('{app}') + '"',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
#ifndef IsolatedTest
  ExtractTemporaryFile('manage-install.ps1');
  if not Manage(ExpandConstant('{tmp}\manage-install.ps1'), 'Prepare') then
    Result := 'Nao foi possivel preparar a instalacao. Verifique se a porta 8080 esta em uso por outra instalacao.';
#endif
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
#ifndef IsolatedTest
  if CurStep = ssPostInstall then
    if not Manage(ExpandConstant('{app}\manage-install.ps1'), 'Install') then
      RaiseException('Nao foi possivel iniciar o CDTI. Confira a tarefa CDTI Server e ProgramData\CDTI\server-error.log.');
#endif
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
#ifndef IsolatedTest
  Result := Manage(ExpandConstant('{app}\manage-install.ps1'), 'Uninstall');
  if not Result then MsgBox('Nao foi possivel parar o CDTI. Os arquivos e dados foram preservados.', mbError, MB_OK);
#endif
end;
