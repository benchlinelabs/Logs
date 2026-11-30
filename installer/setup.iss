#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif

[Setup]
AppId={{8F91D2D3-7218-4D9E-B2D7-498E6B389012}
AppName=Logs
AppVersion={#AppVersion}
AppPublisher=Benchline Software
AppPublisherURL=https://benchlinelabs.github.io/
DefaultDirName={localappdata}\Programs\Logs
DefaultGroupName=Logs
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Logs-Setup-{#AppVersion}
SetupIconFile=..\geologs\static\assets\logs_app.ico
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\Logs\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Logs"; Filename: "{app}\Logs.exe"; IconFilename: "{app}\Logs.exe"
Name: "{autodesktop}\Logs"; Filename: "{app}\Logs.exe"; IconFilename: "{app}\Logs.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Logs.exe"; Description: "Ejecutar Logs v{#AppVersion}"; Flags: nowait postinstall skipifsilent
