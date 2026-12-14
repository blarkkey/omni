# Construit l'installateur Windows : dist\installer\OMNI-Setup-<version>.exe
# Usage : .\tools\build_installer.ps1
# Prérequis : Inno Setup 6 (winget install JRSoftware.InnoSetup)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$iss = Join-Path $root 'installer\OMNI.iss'
if (-not (Test-Path -LiteralPath $iss)) {
  throw "Script Inno Setup introuvable : $iss"
}

$required = @(
  'OMNI.exe',
  'OMNI-Server.exe',
  'app.py',
  'omni.ico',
  'Microsoft.Web.WebView2.Core.dll',
  'Microsoft.Web.WebView2.WinForms.dll',
  'WebView2Loader.dll'
)
foreach ($file in $required) {
  $path = Join-Path $root $file
  if (-not (Test-Path -LiteralPath $path)) {
    throw "Fichier manquant : $path (lance d'abord tools\build_native.ps1 et tools\build_server.ps1)"
  }
}

$candidates = @(
  (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'),
  (Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe'),
  (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe')
)
$iscc = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $iscc) {
  $command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
  if ($command) {
    $iscc = $command.Source
  }
}
if (-not $iscc) {
  throw "Inno Setup introuvable. Installe-le avec : winget install JRSoftware.InnoSetup"
}

& $iscc $iss
if ($LASTEXITCODE -ne 0) {
  throw "La compilation de l'installateur a échoué (code $LASTEXITCODE)."
}

$setup = Get-ChildItem -LiteralPath (Join-Path $root 'dist\installer') -Filter 'OMNI-Setup-*.exe' |
  Sort-Object LastWriteTime -Descending |
  Select-Object -First 1
if (-not $setup) {
  throw "L'installateur n'a pas été produit."
}

$size = [math]::Round($setup.Length / 1MB, 1)
Write-Host "Terminé : $($setup.FullName) ($size Mo)" -ForegroundColor Green
