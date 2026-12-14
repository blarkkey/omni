# OMNI — lecture de la session média Windows (GSMTC).
# Écrit un petit fichier JSON toutes les 6 secondes. Aucune donnée ne quitte
# le PC : le lanceur décide ensuite de la partager ou non avec les amis.
param(
    [Parameter(Mandatory = $true)][string]$Path
)

$ErrorActionPreference = "SilentlyContinue"
$ProgressPreference = "SilentlyContinue"

try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
    $asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq "AsTask" -and
        $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq "IAsyncOperation`1"
    })[0]
} catch {
    # Pas de WinRT : on écrit un état vide et on s'arrête proprement.
    $empty = '{"title":"","artist":"","source":"","status":"","at":' + [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() + '}'
    [System.IO.File]::WriteAllText($Path, $empty, (New-Object System.Text.UTF8Encoding($false)))
    exit 0
}

function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(6000) | Out-Null
    if ($netTask.IsCompleted) { return $netTask.Result }
    return $null
}

$manager = $null
$encoding = New-Object System.Text.UTF8Encoding($false)

while ($true) {
    $payload = @{
        title  = ""
        artist = ""
        source = ""
        status = ""
        at     = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    }
    try {
        if ($null -eq $manager) {
            $manager = Await ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
        }
        if ($null -ne $manager) {
            foreach ($session in $manager.GetSessions()) {
                $playback = $session.GetPlaybackInfo()
                if ($null -eq $playback -or $playback.PlaybackStatus.ToString() -ne "Playing") {
                    continue
                }
                $props = Await ($session.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
                if ($null -eq $props -or [string]::IsNullOrWhiteSpace($props.Title)) {
                    continue
                }
                $source = [string]$session.SourceAppUserModelId
                if ($source -like "*!*") {
                    $parts = $source.Split("!")
                    $source = $parts[$parts.Length - 1]
                }
                $payload.title = [string]$props.Title
                $payload.artist = [string]$props.Artist
                $payload.source = $source
                $payload.status = "Playing"
                break
            }
        }
    } catch {
        $manager = $null
    }

    try {
        $json = $payload | ConvertTo-Json -Compress
        $tmp = "$Path.tmp"
        [System.IO.File]::WriteAllText($tmp, $json, $encoding)
        Move-Item -Force $tmp $Path
    } catch {
        # Le dossier a peut-être été supprimé : on réessaie au prochain tour.
    }

    Start-Sleep -Seconds 6
}
