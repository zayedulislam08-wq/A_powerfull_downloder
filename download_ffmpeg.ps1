[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
$ZipPath = "ffmpeg.zip"
$OutPath = "ffmpeg_out"

Write-Host "Downloading FFmpeg..."
Invoke-WebRequest -Uri $Url -OutFile $ZipPath

Write-Host "Extracting FFmpeg..."
Expand-Archive -Path $ZipPath -DestinationPath $OutPath -Force

Write-Host "Moving EXEs..."
$exes = Get-ChildItem -Path $OutPath -Filter "*.exe" -Recurse
foreach ($exe in $exes) {
    if ($exe.Name -eq "ffmpeg.exe" -or $exe.Name -eq "ffprobe.exe") {
        Move-Item -Path $exe.FullName -Destination ".\" -Force
    }
}

Write-Host "Cleaning up..."
Remove-Item -Path $ZipPath -Force
Remove-Item -Path $OutPath -Recurse -Force

Write-Host "Generating an empty icon (placeholder) since Python Pillow failed..."
New-Item -Path "icon.ico" -ItemType "file" -Force | Out-Null
