[Setup]
AppId=TMSHeadSeg.Workbench.Standard
AppName=MRI Workbench Standard
AppVersion={#Version}
DefaultDirName={localappdata}\Programs\TMSWorkbench
PrivilegesRequired=lowest
UsePreviousAppDir=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=Workbench-E5-{#Version}-x64
Compression=lzma2/fast
SolidCompression=yes
UninstallDisplayIcon={app}\MRI Workbench Standard.exe
DisableProgramGroupPage=yes

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\MRI Workbench Standard"; Filename: "{app}\MRI Workbench Standard.exe"
