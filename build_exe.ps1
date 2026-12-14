# Construit une version autonome de OMNI (sans Python côté destinataire).
# Usage : .\build_exe.ps1
#         .\build_exe.ps1 -Console   (garde une console pour le débogage)

param(
  [switch]$Console
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location $root

$mode = if ($Console) { '--console' } else { '--windowed' }

Write-Host "Construction de OMNI.exe…" -ForegroundColor Cyan
python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  $mode `
  --name OMNI `
  --icon omni.ico `
  --noupx `
  --add-data "ui;ui" `
  --add-data "tools;tools" `
  --add-data "omni.ico;." `
  app.py

if ($LASTEXITCODE -ne 0) {
  throw "PyInstaller a échoué (code $LASTEXITCODE)."
}

$exe = Join-Path $root 'dist\OMNI.exe'
if (-not (Test-Path -LiteralPath $exe)) {
  throw "L'exécutable n'a pas été produit."
}

$size = [math]::Round((Get-Item -LiteralPath $exe).Length / 1MB, 1)
Write-Host "Terminé : $exe ($size Mo)" -ForegroundColor Green
