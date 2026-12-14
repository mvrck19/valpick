$ErrorActionPreference = "Stop"

$AppDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonW = (Get-Command pythonw.exe).Source
$Script = Join-Path $AppDir "overlay_app.py"
$Icon = Join-Path $AppDir "valpick.ico"

$WshShell = New-Object -ComObject WScript.Shell

$Locations = @(
    (Join-Path ([Environment]::GetFolderPath("Desktop")) "VALPICK Overlay.lnk"),
    (Join-Path ([Environment]::GetFolderPath("Programs")) "VALPICK Overlay.lnk")
)

foreach ($LnkPath in $Locations) {
    $Shortcut = $WshShell.CreateShortcut($LnkPath)
    $Shortcut.TargetPath = $PythonW
    $Shortcut.Arguments = "`"$Script`""
    $Shortcut.WorkingDirectory = $AppDir
    $Shortcut.IconLocation = "$Icon,0"
    $Shortcut.Description = "VALPICK // HUD - Valorant Agent Pick Overlay (Alt+V)"
    $Shortcut.Save()
    Write-Output "Created shortcut: $LnkPath"
}
