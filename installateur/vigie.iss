; Installateur Windows. construire.py fournit Version et Icone.
[Setup]
AppId={{5B0D0C0E-6B2B-4C53-9B7E-5D3F6C1A7E42}
AppName=Vigie
AppVersion={#Version}
AppPublisher=Aelxen
AppPublisherURL=https://github.com/Aelxen/vigie
; Dans le dossier du compte : aucun droit d'administrateur n'est demandé.
PrivilegesRequired=lowest
DefaultDirName={autopf}\Vigie
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
SetupIconFile={#Icone}
UninstallDisplayIcon={app}\Vigie.exe
OutputDir=..\dist
OutputBaseFilename=Vigie-{#Version}-windows
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; Les composants d'une version précédente ne doivent pas se mélanger aux nouveaux.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Vigie\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\Vigie"; Filename: "{app}\Vigie.exe"; AppUserModelID: "Vigie.frwiki"
Name: "{autodesktop}\Vigie"; Filename: "{app}\Vigie.exe"; AppUserModelID: "Vigie.frwiki"; Tasks: bureau

[Run]
Filename: "{app}\Vigie.exe"; Description: "{cm:LaunchProgram,Vigie}"; Flags: nowait postinstall skipifsilent
; Mise à jour demandée depuis Vigie : elle se rouvre seule.
Filename: "{app}\Vigie.exe"; Flags: nowait skipifnotsilent

[Code]
const
  SYNCHRONIZE = $00100000;

function OpenProcess(Acces: DWORD; Heritage: BOOL; Processus: DWORD): THandle;
  external 'OpenProcess@kernel32.dll stdcall';
function WaitForSingleObject(Objet: THandle; Delai: DWORD): DWORD;
  external 'WaitForSingleObject@kernel32.dll stdcall';
function CloseHandle(Objet: THandle): BOOL;
  external 'CloseHandle@kernel32.dll stdcall';

// /ATTENDRE=<numéro> : Vigie se ferme avant d'être remplacée, une minute au plus.
function InitializeSetup(): Boolean;
var
  Processus: Integer;
  Objet: THandle;
begin
  Processus := StrToIntDef(ExpandConstant('{param:ATTENDRE|0}'), 0);
  if Processus > 0 then
  begin
    Objet := OpenProcess(SYNCHRONIZE, False, Processus);
    if Objet <> 0 then
    begin
      WaitForSingleObject(Objet, 60000);
      CloseHandle(Objet);
    end;
  end;
  Result := True;
end;

// Le dossier, ou le premier de ses parents qui existe, accepte-t-il un nouveau fichier ?
function Inscriptible(Dossier: String): Boolean;
var
  Essai, Parent: String;
begin
  while not DirExists(Dossier) do
  begin
    Parent := ExtractFileDir(Dossier);
    if (Parent = '') or (Parent = Dossier) then
    begin
      Result := False;
      Exit;
    end;
    Dossier := Parent;
  end;
  Essai := AddBackslash(Dossier) + 'vigie-essai.tmp';
  Result := SaveStringToFile(Essai, '', False);
  if Result then
    DeleteFile(Essai);
end;

// Une mise à jour reprend le dossier de la version installée, que ce compte ne peut pas
// toujours modifier : « Program Files », par exemple. Elle s'installe alors dans le sien.
procedure InitializeWizard();
var
  Ancien, Nouveau: String;
begin
  Ancien := WizardDirValue;
  Nouveau := ExpandConstant('{autopf}\Vigie');
  if (CompareText(Ancien, Nouveau) = 0) or Inscriptible(Ancien) then
    Exit;
  WizardForm.DirEdit.Text := Nouveau;
  SuppressibleMsgBox('Windows refuse l''accès à ' + Ancien + '.' + #13#10#13#10
    + 'Vigie va donc s''installer dans ' + Nouveau + '. Tes réglages sont conservés. '
    + 'Si tu avais épinglé Vigie à la barre des tâches, épingle-la de nouveau.',
    mbInformation, MB_OK, IDOK);
end;

// Dossier choisi à la main.
function NextButtonClick(Page: Integer): Boolean;
begin
  Result := (Page <> wpSelectDir) or Inscriptible(WizardDirValue);
  if not Result then
    SuppressibleMsgBox('Windows refuse l''accès à ' + WizardDirValue + '. Choisis un autre '
      + 'dossier, ou garde celui proposé au départ.', mbError, MB_OK, IDOK);
end;
