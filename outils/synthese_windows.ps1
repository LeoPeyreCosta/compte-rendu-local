# Synthèse vocale avec les voix Windows (API Windows.Media.SpeechSynthesis).
#
# Entrée : un fichier JSON, liste de { "voix": "Julie", "ssml": "<speak …>", "fichier": "…wav" }.
# Sortie : un fichier WAV par élément.
# Appelé par generer_audio.py ; Windows 10 ou 11 avec les voix françaises installées.

param([Parameter(Mandatory = $true)][string]$Liste)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]

$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq "IAsyncOperation``1"
    })[0]

function Attendre($operation, [Type]$type) {
    $tache = $asTask.MakeGenericMethod($type).Invoke($null, @($operation))
    $tache.Wait(-1) | Out-Null
    $tache.Result
}

$voix = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices
$synthe = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$elements = Get-Content -Raw -Encoding UTF8 $Liste | ConvertFrom-Json

foreach ($element in $elements) {
    $choisie = $voix | Where-Object { $_.DisplayName -like "*$($element.voix)*" -and $_.Language -eq "fr-FR" } | Select-Object -First 1
    if ($null -eq $choisie) { throw "Voix française introuvable : $($element.voix)" }
    $synthe.Voice = $choisie
    $flux = Attendre ($synthe.SynthesizeSsmlToStreamAsync($element.ssml)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
    $lecteur = New-Object Windows.Storage.Streams.DataReader($flux.GetInputStreamAt(0))
    $taille = [uint32]$flux.Size
    Attendre ($lecteur.LoadAsync($taille)) ([uint32]) | Out-Null
    $octets = New-Object byte[] $taille
    $lecteur.ReadBytes($octets)
    [IO.File]::WriteAllBytes($element.fichier, $octets)
}
