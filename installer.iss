[Setup]
AppName=MJS Studio
AppVersion=7.28
AppPublisher=Muhammad Javaid Soomro
DefaultDirName={localappdata}\Programs\MJS Studio
PrivilegesRequired=lowest
OutputBaseFilename=MJS_Studio_Setup
Compression=lzma2
SolidCompression=yes
[Files]
Source: "dist\MJS Studio\*"; DestDir: "{app}"; Flags: recursesubdirs
[Icons]
Name: "{autodesktop}\MJS Studio"; Filename: "{app}\MJS Studio.exe"
Name: "{autoprograms}\MJS Studio"; Filename: "{app}\MJS Studio.exe"
[Run]
Filename: "{app}\MJS Studio.exe"; Description: "Open MJS Studio"; Flags: nowait postinstall
