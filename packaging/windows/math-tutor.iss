; Windows installer for Math Tutor (Inno Setup 6).
;
; Build from the repository root, after the PyInstaller bundle is in dist\math-tutor\:
;   iscc /DAppVersion=0.1.0 packaging\windows\math-tutor.iss
; -> dist\MathTutorSetup-0.1.0.exe. The release workflow does this. See docs/RELEASING.md.
;
; - Installs for the current user only, so no administrator password is needed.
; - Installs Ollama (the AI helper) if it's missing. The tutor downloads the AI model
;   itself when it first starts. A failed Ollama download doesn't stop the install:
;   lessons work without the AI. /SKIPOLLAMA=1 skips it (offline installs, CI).
; - Starts the tutor when the installer finishes.
; - Learner data is in %LOCALAPPDATA%\MathTutor, so uninstalling keeps progress.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#define OllamaUrl "https://ollama.com/download/OllamaSetup.exe"

[Setup]
AppId={{8FD07F91-6687-455A-AF3B-3EAE76FFA016}
AppName=Math Tutor
AppVersion={#AppVersion}
AppPublisher=Math Tutor contributors
AppPublisherURL=https://github.com/snipher-marube/math-tutor-ai
DefaultDirName={autopf}\Math Tutor
DefaultGroupName=Math Tutor
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=MathTutorSetup-{#AppVersion}
SetupIconFile=..\icons\math-tutor.ico
UninstallDisplayIcon={app}\math-tutor.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Put a Math Tutor icon on the desktop"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\..\dist\math-tutor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Math Tutor"; Filename: "{app}\math-tutor.exe"
Name: "{autodesktop}\Math Tutor"; Filename: "{app}\math-tutor.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\math-tutor.exe"; Description: "Start Math Tutor now"; Flags: nowait postinstall skipifsilent

[Code]
var
  DownloadPage: TDownloadWizardPage;
  OllamaDownloaded: Boolean;

function OllamaInstalled: Boolean;
begin
  Result := FileExists(ExpandConstant('{localappdata}\Programs\Ollama\ollama.exe'))
    or (FileSearch('ollama.exe', GetEnv('PATH')) <> '');
end;

function SkipOllama: Boolean;
begin
  Result := ExpandConstant('{param:SKIPOLLAMA|0}') = '1';
end;

procedure Say(Text: String);
begin
  Log(Text);
  if not WizardSilent then
    MsgBox(Text, mbInformation, MB_OK);
end;

procedure InitializeWizard;
begin
  DownloadPage := CreateDownloadPage('Downloading the AI helper',
    'Math Tutor uses Ollama, a free AI helper that runs on this computer.', nil);
end;

// Download Ollama on "Install", before files are copied, with a progress page.
function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID <> wpReady) or SkipOllama or OllamaInstalled then
    Exit;
  DownloadPage.Clear;
  DownloadPage.Add('{#OllamaUrl}', 'OllamaSetup.exe', '');
  DownloadPage.Show;
  try
    try
      DownloadPage.Download;
      OllamaDownloaded := True;
    except
      Say('The AI helper (Ollama) could not be downloaded: ' + GetExceptionMessage + #13#10#13#10 +
        'Math Tutor will still install, and lessons work without it. ' +
        'You can install Ollama later from https://ollama.com/download');
    end;
  finally
    DownloadPage.Hide;
  end;
end;

// Install Ollama after Math Tutor's own files are in place.
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if (CurStep <> ssPostInstall) or not OllamaDownloaded then
    Exit;
  WizardForm.StatusLabel.Caption := 'Installing the AI helper (Ollama)...';
  if not Exec(ExpandConstant('{tmp}\OllamaSetup.exe'), '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART',
    '', SW_SHOW, ewWaitUntilTerminated, ResultCode) or (ResultCode <> 0) then
    Say('The AI helper (Ollama) could not be installed (code ' + IntToStr(ResultCode) + '). ' +
      'Lessons work without it. You can install it later from https://ollama.com/download');
end;
