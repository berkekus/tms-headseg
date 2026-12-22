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

[Run]
Filename: "{app}\MRI Workbench Standard.exe"; Flags: nowait; Check: IsWorkbenchUpdate

[Code]
function OpenProcess(Access: LongWord; Inherit: Boolean; PID: LongWord): THandle;
  external 'OpenProcess@kernel32.dll stdcall';
function WaitForSingleObject(Process: THandle; Timeout: LongWord): LongWord;
  external 'WaitForSingleObject@kernel32.dll stdcall';
function CloseHandle(Handle: THandle): Boolean;
  external 'CloseHandle@kernel32.dll stdcall';

function IsWorkbenchUpdate: Boolean;
begin
  Result := ExpandConstant('{param:WORKBENCHPID|}') <> '';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Process: THandle;
begin
  Result := '';
  if not IsWorkbenchUpdate then Exit;
  Process := OpenProcess($00100000, False, StrToInt(ExpandConstant('{param:WORKBENCHPID|0}')));
  if Process <> 0 then begin
    if WaitForSingleObject(Process, 60000) <> 0 then
      Result := 'Close MRI Workbench and try again.';
    CloseHandle(Process);
  end;
end;
