; AutoLight kurulum sihirbazı (Inno Setup 6). build.ps1 tarafından çağrılır.
#ifndef AppVer
  #define AppVer "1.1.0"
#endif
[Setup]
AppId={{B7C1E2A4-5D3F-4A8E-9C61-0A17011647E1}
AppName=AutoLight
AppVersion={#AppVer}
AppPublisher=AutoLight
DefaultDirName={autopf}\AutoLight
DefaultGroupName=AutoLight
OutputBaseFilename=AutoLight-Setup
OutputDir=Output
PrivilegesRequired=admin
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\AutoLight.exe

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaüstü kısayolu oluştur"
Name: "autostart"; Description: "Windows ile birlikte otomatik başlat"

[Files]
Source: "dist\AutoLight\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\AutoLight"; Filename: "{app}\AutoLight.exe"
Name: "{autodesktop}\AutoLight"; Filename: "{app}\AutoLight.exe"; Tasks: desktopicon

[Run]
; Otomatik başlatma girdisi, kurulumu başlatan kullanıcı adına yazılır
Filename: "{app}\AutoLight.exe"; Parameters: "--autostart-on"; Flags: runasoriginaluser runhidden; Tasks: autostart
Filename: "{app}\AutoLight.exe"; Description: "AutoLight'ı başlat"; Flags: postinstall nowait skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{app}\AutoLight.exe"; Parameters: "--autostart-off"; Flags: runhidden; RunOnceId: "AutostartOff"
Filename: "taskkill"; Parameters: "/im AutoLight.exe /f"; Flags: runhidden; RunOnceId: "KillApp"
