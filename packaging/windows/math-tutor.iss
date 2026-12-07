; Windows installer for Tally AI (Inno Setup 6).
;
; Build from the repository root, after the PyInstaller bundle is in dist\math-tutor\:
;   iscc /DAppVersion=0.1.0 packaging\windows\math-tutor.iss
; -> dist\MathTutorSetup-0.1.0.exe. The release workflow does this. See docs/RELEASING.md.
;
; - Installs for the current user only, so no administrator password is needed.
; - Installs Ollama (the AI helper) if it's missing. The tutor downloads the AI model
;   itself when it first starts. A failed Ollama download doesn't stop the install:
;   lessons work without the AI. /SKIPOLLAMA=1 skips it (offline installs, CI).
; - If Ollama didn't install (no internet, or it was closed part way), the Start Menu
;   shortcut "Tally AI - Install the AI helper" installs it later
;   (math-tutor.exe --install-ai). Running this installer again also retries it.
; - Starts the tutor when the installer finishes.
; - Learner data is in %LOCALAPPDATA%\MathTutor, so uninstalling keeps progress.
; - "Update now" in the app runs this installer over the old version with
;   /SILENT /CLOSEAPPLICATIONS /SKIPOLLAMA=1 /RESTARTAFTERUPDATE=1: the last switch
;   starts the new version (with --after-update) when it's done.
;   See backend/services/update_installer.py.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#define OllamaUrl "https://ollama.com/download/OllamaSetup.exe"

[Setup]
AppId={{8FD07F91-6687-455A-AF3B-3EAE76FFA016}
AppName=Tally AI
AppVersion={#AppVersion}
AppPublisher=Tally AI contributors
AppPublisherURL=https://github.com/snipher-marube/math-tutor-ai
; The folder keeps the app's old name, so updates install into the same place.
DefaultDirName={autopf}\Math Tutor
DefaultGroupName=Tally AI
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
; The app closes itself before an update. Windows mustn't start it again as well:
; the [Run] entry for updates does that.
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Put a Tally AI icon on the desktop"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\..\dist\math-tutor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Shortcuts from before the app was called Tally AI (0.4.0 and older).
Type: files; Name: "{autoprograms}\Math Tutor.lnk"
Type: files; Name: "{autodesktop}\Math Tutor.lnk"
Type: files; Name: "{autoprograms}\Math Tutor - Install the AI helper.lnk"

[Icons]
Name: "{autoprograms}\Tally AI"; Filename: "{app}\math-tutor.exe"
Name: "{autodesktop}\Tally AI"; Filename: "{app}\math-tutor.exe"; Tasks: desktopicon
Name: "{autoprograms}\Tally AI - Install the AI helper"; Filename: "{app}\math-tutor.exe"; Parameters: "--install-ai"
Name: "{autoprograms}\Tally AI - Measure this computer"; Filename: "{app}\math-tutor.exe"; Parameters: "--benchmark"

[Run]
Filename: "{app}\math-tutor.exe"; Description: "Start Tally AI now"; Flags: nowait postinstall skipifsilent
Filename: "{app}\math-tutor.exe"; Parameters: "--after-update"; Flags: nowait; Check: RestartAfterUpdate

[Code]
var
  DownloadPage: TDownloadWizardPage;
  OllamaDownloaded: Boolean;

// Ollama's installer writes its uninstaller last, so ollama.exe without unins000.exe
// is an install that was cut off: it counts as missing and is installed again.
// Same rule as ollama_installed() in backend/launcher.py.
function OllamaInstalled: Boolean;
var
  Dir: String;
begin
  Dir := ExpandConstant('{localappdata}\Programs\Ollama\');
  if FileExists(Dir + 'ollama.exe') then
    Result := FileExists(Dir + 'unins000.exe')
  else
    Result := FileSearch('ollama.exe', GetEnv('PATH')) <> '';
end;

function RestartAfterUpdate: Boolean;
begin
  Result := ExpandConstant('{param:RESTARTAFTERUPDATE|0}') = '1';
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
    'Tally AI uses Ollama, a free AI helper that runs on this computer.', nil);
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
        'Tally AI will still install, and lessons work without it. ' +
        'You can install it later: open "Tally AI - Install the AI helper" from the Start menu.');
    end;
  finally
    DownloadPage.Hide;
  end;
end;

// Install Ollama after Tally AI's own files are in place.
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
      'Lessons work without it. ' + 'You can install it later: open "Tally AI - Install the AI helper" from the Start menu.');
end;
