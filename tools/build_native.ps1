# Construit la fenêtre native OMNI (WebView2) : OMNI.exe
# Usage : .\tools\build_native.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $csc)) {
  throw "Compilateur C# introuvable : $csc"
}

$frameworkReferences = @(
  'System.dll',
  'System.Core.dll',
  'System.Drawing.dll',
  'System.Windows.Forms.dll'
)

$localReferences = @(
  'Microsoft.Web.WebView2.Core.dll',
  'Microsoft.Web.WebView2.WinForms.dll'
)

foreach ($reference in $localReferences) {
  $path = Join-Path $root $reference
  if (-not (Test-Path -LiteralPath $path)) {
    throw "Référence manquante : $path"
  }
}

$compilerArgs = @(
  '/nologo',
  '/target:winexe',
  '/platform:anycpu',
  '/optimize+',
  '/codepage:65001',
  "/win32icon:$(Join-Path $root 'omni.ico')",
  "/win32manifest:$(Join-Path $root 'native\OMNI.exe.manifest')",
  "/out:$(Join-Path $root 'OMNI.exe')",
  (Join-Path $root 'native\OmniApp.cs')
)

foreach ($reference in $frameworkReferences) {
  $compilerArgs += "/reference:$reference"
}

foreach ($reference in $localReferences) {
  $compilerArgs += "/reference:$(Join-Path $root $reference)"
}

& $csc $compilerArgs
if ($LASTEXITCODE -ne 0) {
  throw "La compilation a échoué (code $LASTEXITCODE)."
}

$exe = Join-Path $root 'OMNI.exe'
$size = [math]::Round((Get-Item -LiteralPath $exe).Length / 1KB, 0)
Write-Host "Terminé : $exe ($size Ko)" -ForegroundColor Green
