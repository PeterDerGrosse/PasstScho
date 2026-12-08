; Inno-Setup-Skript für PasstScho (bis Block 118: Werkzeugkontur). Aufruf über installer\bauen.bat.
; Installation je Benutzer ohne Adminrechte nach %LOCALAPPDATA%\Programs\PasstScho.
;
; Umbenennung (Block 119): Die AppId bleibt, damit ein Update die alte Installation ersetzt und in der
; Systemsteuerung nur ein Eintrag steht. UsePreviousAppDir bleibt auf dem Standard yes: Ein Update landet im
; bisherigen Ordner (meist ...\Programs\Werkzeugkontur), nur Neuinstallationen nehmen DefaultDirName. Ein Umzug
; des Ordners würde den alten mit seinem Deinstallationsprotokoll verwaist zurücklassen. Die Startmenügruppe
; dagegen zieht um (UsePreviousGroup=no); alte Verknüpfungen und die alte exe räumt [InstallDelete] weg.

#define AppName "PasstScho"
#define AppExe "PasstScho.exe"
#ifndef AppVersion
  #define AppVersion "0.8.0"
#endif

[Setup]
AppId={{2698CA5F-33E0-4409-B38C-8799BE8417B3}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppName}
DefaultDirName={localappdata}\Programs\{#AppName}
UsePreviousAppDir=yes
DefaultGroupName={#AppName}
UsePreviousGroup=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=PasstScho-Setup-{#AppVersion}
SetupIconFile=..\src\werkzeugkontur\bilder\passtscho.ico
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#AppExe}
WizardStyle=modern

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Reste der Installation unter dem alten Namen Werkzeugkontur
Type: files; Name: "{app}\Werkzeugkontur.exe"
; Die Desktop-Verknüpfung fällt auch weg, wenn der Nutzer sie selbst angelegt hat; das nehmen wir hin, sie zeigte
; ohnehin auf die gelöschte Werkzeugkontur.exe.
Type: files; Name: "{userdesktop}\Werkzeugkontur.lnk"
Type: files; Name: "{userprograms}\Werkzeugkontur\Werkzeugkontur.lnk"
Type: files; Name: "{userprograms}\Werkzeugkontur\Werkzeugkontur deinstallieren.lnk"
Type: dirifempty; Name: "{userprograms}\Werkzeugkontur"

[Files]
Source: "..\dist\PasstScho\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; AppUserModelID wie im Programm (programm.taskleiste_kennung), damit angeheftete Verknüpfung und Fenster zusammengehören
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "PasstScho"
Name: "{group}\{#AppName} deinstallieren"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon; AppUserModelID: "PasstScho"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
