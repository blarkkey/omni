# Déploie le service social OMNI sur Cloudflare Workers + D1.
# Usage : powershell -ExecutionPolicy Bypass -File .\deploy.ps1

param(
    [string]$DatabaseName = "omni-social",
    [string]$Location = "weur"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Write-Step([string]$Text) {
    Write-Host ""
    Write-Host "== $Text" -ForegroundColor Cyan
}

function Invoke-Wrangler {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $output = & npx wrangler @Arguments 2>&1 | Out-String
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    if ($code -ne 0) {
        throw "La commande « wrangler $($Arguments -join ' ') » a échoué :`n$output"
    }
    return $output
}

Write-Host "OMNI Social — déploiement Cloudflare" -ForegroundColor Magenta
Write-Host "Base D1 : $DatabaseName ($Location)"

# --------------------------------------------------------------------------- #
#  1. Connexion Cloudflare
# --------------------------------------------------------------------------- #

Write-Step "Connexion à Cloudflare"
$who = Invoke-Wrangler whoami
if ($who -match "not authenticated|wrangler login") {
    if ($env:CLOUDFLARE_API_TOKEN) {
        throw "Le jeton CLOUDFLARE_API_TOKEN est invalide ou expiré."
    }
    Write-Host "Aucune session Cloudflare. Une page de connexion va s'ouvrir dans ton navigateur."
    & npx wrangler login
    if ($LASTEXITCODE -ne 0) {
        throw "La connexion Cloudflare a été annulée."
    }
    $who = Invoke-Wrangler whoami
    if ($who -match "not authenticated") {
        throw "La connexion Cloudflare n'a pas abouti. Réessaie."
    }
}
$account = ([regex]::Match($who, '(?m)^\s*[^\r\n]+@[^\r\n]+\s*$')).Value.Trim()
if ($account) { Write-Host "Connecté : $account" }

# --------------------------------------------------------------------------- #
#  2. Base D1 (créée une seule fois, réutilisée ensuite)
# --------------------------------------------------------------------------- #

Write-Step "Base D1 « $DatabaseName »"
$rawList = Invoke-Wrangler d1 list --json
$start = $rawList.IndexOf("[")
if ($start -lt 0) {
    throw "Impossible de lire la liste des bases D1 :`n$rawList"
}
$databases = @()
try {
    $databases = @($rawList.Substring($start) | ConvertFrom-Json)
} catch {
    throw "Réponse inattendue de « wrangler d1 list --json » :`n$rawList"
}

$existing = $databases | Where-Object { $_.name -eq $DatabaseName } | Select-Object -First 1
if ($existing) {
    $databaseId = [string]$existing.uuid
    Write-Host "Base existante : $databaseId"
} else {
    Write-Host "Création de la base…"
    $created = Invoke-Wrangler d1 create $DatabaseName --location $Location
    $match = [regex]::Match($created, 'database_id\s*=\s*"([^"]+)"')
    if (-not $match.Success) {
        throw "La base a peut-être été créée, mais son identifiant est introuvable :`n$created"
    }
    $databaseId = $match.Groups[1].Value
    Write-Host "Base créée : $databaseId"
}

$tomlPath = Join-Path $PSScriptRoot "wrangler.toml"
$toml = Get-Content -Raw $tomlPath
$toml = [regex]::Replace($toml, 'database_id\s*=\s*"[^"]*"', 'database_id = "' + $databaseId + '"')
$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($tomlPath, $toml, $utf8)
Write-Host "wrangler.toml mis à jour."

# --------------------------------------------------------------------------- #
#  3. Schéma SQL
# --------------------------------------------------------------------------- #

Write-Step "Schéma SQL"
$schemaPath = Join-Path $PSScriptRoot "schema.sql"
$schema = Invoke-Wrangler d1 execute $DatabaseName --remote "--file=$schemaPath"
Write-Host "Tables vérifiées (CREATE IF NOT EXISTS)."

# --------------------------------------------------------------------------- #
#  4. Déploiement du Worker
# --------------------------------------------------------------------------- #

Write-Step "Déploiement du Worker"
$deployed = Invoke-Wrangler deploy
Write-Host $deployed

$url = [regex]::Match($deployed, 'https://[a-z0-9][a-z0-9.-]*\.workers\.dev').Value
Write-Host ""
if ($url) {
    Write-Host "Service déployé : $url" -ForegroundColor Green
    Write-Host ""
    Write-Host "Teste-le avec :"
    Write-Host "  Invoke-RestMethod $url/v1/health"
    Write-Host ""
    Write-Host "Inscris cette adresse dans OMNI (Amis → Configurer le service)" -ForegroundColor Yellow
    Write-Host "ou dans SOCIAL_DEFAULT_URL (app.py) avant de construire l'installateur." -ForegroundColor Yellow
} else {
    Write-Host "Worker déployé, mais l'adresse n'a pas été détectée." -ForegroundColor Yellow
    Write-Host "Ouvre Cloudflare → Workers & Pages → omni-social pour la copier." -ForegroundColor Yellow
}
