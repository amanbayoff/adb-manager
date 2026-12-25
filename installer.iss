; Inno Setup script. Per-user install, so the built-in updater can replace the exe without admin rights.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{714EE3F0-0F8E-4CDD-822D-CC4A24D30178}
AppName=ADB Manager
AppVersion={#AppVersion}
AppPublisher=amanbayoff
DefaultDirName={localappdata}\Programs\adb-manager
DefaultGroupName=ADB Manager
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=adb-manager-setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\adb-manager.exe
SetupIconFile=icon.ico
; origin and donationware note of VB-CABLE: VB-Audio's condition for passing it on
InfoBeforeFile=third_party\vbcable\INSTALLER.txt

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "pkg\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ADB Manager"; Filename: "{app}\adb-manager.exe"
Name: "{group}\{cm:UninstallProgram,ADB Manager}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\ADB Manager"; Filename: "{app}\adb-manager.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\adb-manager.exe"; Description: "{cm:LaunchProgram,ADB Manager}"; Flags: nowait postinstall skipifsilent

[Registry]
; "Start with Windows" is set by the app itself; uninstall removes it so no dead entry stays
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "ADB Manager"; Flags: uninsdeletevalue

[UninstallDelete]
Type: files; Name: "{app}\settings.json"
Type: files; Name: "{app}\adb-manager.log"
Type: filesandordirs; Name: "{app}\update-cache"
Type: filesandordirs; Name: "{app}\cache"
Type: filesandordirs; Name: "{app}\shortcuts"
Type: files; Name: "{app}\adb-manager.exe.old"

[Code]
// The adb server of the installed copy keeps running after the program is closed and holds adb.exe.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  if FileExists(ExpandConstant('{app}\adb.exe')) then
  begin
    Exec(ExpandConstant('{app}\adb.exe'), 'kill-server', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Sleep(1000);
  end;
  Result := '';
end;

// The camera (and VB-CABLE, if ADB Manager installed it) lives in Program Files: Windows asks for the administrator to remove it.
procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Code: Integer;
  Tool: String;
begin
  if (Step <> usUninstall) or not IsWin64 then
    exit;
  Tool := ExpandConstant('{commonpf64}\ADB Manager Camera\adbm-cam.exe');
  if FileExists(Tool) then
    if not Exec(Tool, 'remove --camera --mic', '', SW_HIDE, ewWaitUntilTerminated, Code) or ((Code <> 0) and (Code <> 3010)) then
      SuppressibleMsgBox('Камера ADB Manager осталась в Windows. Удалите «ADB Manager Camera» в списке установленных приложений.', mbInformation, MB_OK, IDOK);
end;
