# Petit compagnon de Whalium : écoute la musique en cours et parle à voix haute.
# Lancé par Whalium (pas besoin de le lancer à la main). Il lit des ordres sur l'entrée standard :
#   DIRE <texte>     dit le texte avec une voix française
#   TAIRE            coupe la parole
#   MUSIQUE          répond une ligne JSON : {"joue":true,"titre":"...","artiste":"...","appli":"..."}
#   FIN              s'arrête
$ErrorActionPreference = "SilentlyContinue"
[Console]::InputEncoding = [Text.Encoding]::UTF8
[Console]::OutputEncoding = [Text.Encoding]::UTF8

Add-Type -AssemblyName System.Speech
$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer
$fr = $voix.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like "fr*" } | Select-Object -First 1
if ($fr) { $voix.SelectVoice($fr.VoiceInfo.Name) }
$voix.Rate = 1

# Musique : API Windows « contrôles multimédias » (WinRT), utilisable depuis Windows PowerShell
$musiqueOk = $false
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq "IAsyncOperation``1" } | Select-Object -First 1
    function Attendre($op, [Type]$type) {
        $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
        $null = $t.Wait(3000)
        $t.Result
    }
    $gestionnaire = Attendre ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) `
        ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
    $musiqueOk = $null -ne $gestionnaire
} catch { }

function Musique {
    if (-not $musiqueOk) { return '{"joue":false,"dispo":false}' }
    try {
        $s = $gestionnaire.GetCurrentSession()
        if (-not $s) { return '{"joue":false,"dispo":true}' }
        $joue = $s.GetPlaybackInfo().PlaybackStatus -eq "Playing"
        $infos = Attendre ($s.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
        return (@{ joue = $joue; dispo = $true; titre = "$($infos.Title)"; artiste = "$($infos.Artist)";
                   appli = "$($s.SourceAppUserModelId)" } | ConvertTo-Json -Compress)
    } catch { return '{"joue":false,"dispo":true}' }
}

while ($true) {
    $ligne = [Console]::In.ReadLine()
    if ($null -eq $ligne -or $ligne -eq "FIN") { break }
    if ($ligne.StartsWith("DIRE ")) {
        $voix.SpeakAsyncCancelAll()
        $null = $voix.SpeakAsync($ligne.Substring(5))
    } elseif ($ligne -eq "TAIRE") {
        $voix.SpeakAsyncCancelAll()
    } elseif ($ligne -eq "MUSIQUE") {
        [Console]::Out.WriteLine((Musique))
        [Console]::Out.Flush()
    }
}
