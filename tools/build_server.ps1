# Construit le serveur Python autonome : OMNI-Server.exe
# Usage : .\tools\build_server.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name OMNI-Server `
  --icon omni.ico `
  --noupx `
  --add-data "ui;ui" `
  --add-data "tools;tools" `
  --add-data "omni.ico;." `
  app.py

if ($LASTEXITCODE -ne 0) {
  throw "PyInstaller a échoué (code $LASTEXITCODE)."
}

$built = Join-Path $root 'dist\OMNI-Server.exe'
if (-not (Test-Path -LiteralPath $built)) {
  throw "OMNI-Server.exe n'a pas été produit."
}

Copy-Item -LiteralPath $built -Destination (Join-Path $root 'OMNI-Server.exe') -Force
$size = [math]::Round((Get-Item -LiteralPath (Join-Path $root 'OMNI-Server.exe')).Length / 1MB, 1)
Write-Host "Terminé : OMNI-Server.exe ($size Mo)" -ForegroundColor Green
