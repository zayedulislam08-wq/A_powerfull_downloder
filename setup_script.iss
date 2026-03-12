[Setup]
AppId={{D1A3B05C-2E3C-43D1-9F31-4F426F67F4D5}
AppName=Powerful Downloader
AppVersion=1.0.7
AppPublisher=Ruhul
DefaultDirName={autopf}\Powerful Downloader
DefaultGroupName=Powerful Downloader
OutputDir=Output
OutputBaseFilename=Powerful_Downloader_Setup_v1.0.7
Compression=lzma2/ultra64
SolidCompression=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}";

[Files]
Source: "dist\Powerful_Downloader\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Powerful Downloader"; Filename: "{app}\Powerful_Downloader.exe"
Name: "{commondesktop}\Powerful Downloader"; Filename: "{app}\Powerful_Downloader.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Powerful_Downloader.exe"; Description: "{cm:LaunchProgram,Powerful Downloader}"; Flags: nowait postinstall skipifsilent

[Code]
// Helper function to remove quotes
function RemoveQuotesSafely(const S: String): String;
begin
  Result := S;
  if Length(Result) >= 2 then
  begin
    if (Result[1] = '"') and (Result[Length(Result)] = '"') then
      Result := Copy(Result, 2, Length(Result) - 2);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  UninstallString: String;
begin
  if CurStep = ssInstall then
  begin
    if RegQueryStringValue(HKLM, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{D1A3B05C-2E3C-43D1-9F31-4F426F67F4D5}_is1', 'UninstallString', UninstallString) or
       RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{D1A3B05C-2E3C-43D1-9F31-4F426F67F4D5}_is1', 'UninstallString', UninstallString) then
    begin
      UninstallString := RemoveQuotesSafely(UninstallString);
      Exec(UninstallString, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    end;
  end;
end;
