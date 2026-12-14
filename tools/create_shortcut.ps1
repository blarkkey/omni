param(
  [Parameter(Mandatory = $true)][string]$Target,
  [Parameter(Mandatory = $true)][string]$WorkingDir,
  [string]$Icon,
  [Parameter(Mandatory = $true)][string]$ResultFile
)

$ErrorActionPreference = 'Stop'
$desktop = [Environment]::GetFolderPath('Desktop')
$out = Join-Path $desktop 'OMNI.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($out)
$shortcut.TargetPath = $Target
$shortcut.WorkingDirectory = $WorkingDir
$shortcut.Description = 'OMNI - lanceur de jeux et applications'
if ($Icon -and (Test-Path -LiteralPath $Icon)) {
  $shortcut.IconLocation = "$Icon,0"
}
$shortcut.Save()
[System.IO.File]::WriteAllText($ResultFile, $out, (New-Object System.Text.UTF8Encoding($false)))
