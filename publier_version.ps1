# Publie une nouvelle version de Whalium.
#
#   .\publier_version.ps1 -Version 1.1.0 -Notes "Nouvelles couleurs"
#
# Ce script : met le numéro de version dans whalium_maj.py, fabrique Whalium.exe,
# calcule son empreinte, enregistre le code sur GitHub et crée la version (Release).
# Tous les Whalium installés la verront dans les heures qui suivent.
# Il faut Python, Git et GitHub CLI (gh), et être connecté avec « gh auth login ».

param(
    [Parameter(Mandatory = $true)][string]$Version,
    [Parameter(Mandatory = $true)][string]$Notes
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw "La version doit ressembler à 1.2.3" }
if (git tag --list "v$Version") { throw "La version $Version existe déjà." }

# 1. Numéro de version dans l'appli
$maj = Get-Content whalium_maj.py -Raw -Encoding utf8
$maj = $maj -replace 'VERSION = "[^"]*"', "VERSION = `"$Version`""
[IO.File]::WriteAllText("$PSScriptRoot\whalium_maj.py", $maj, (New-Object Text.UTF8Encoding $false))

# 2. Outil de fabrication (installé une seule fois, dans .venv-build)
if (-not (Test-Path .venv-build\Scripts\python.exe)) {
    python -m venv .venv-build
    .\.venv-build\Scripts\python.exe -m pip install --quiet --disable-pip-version-check pyinstaller
}

# 3. Fabrication de Whalium.exe
$racine = $PSScriptRoot
.\.venv-build\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name Whalium --icon "$racine\whalium.ico" --paths $racine `
    --add-data "$racine\whalium_ecoute.ps1;." `
    --distpath "$racine\dist" --workpath "$racine\build" --specpath "$racine\build" "$racine\whalium.pyw"
if (-not (Test-Path dist\Whalium.exe)) { throw "La fabrication de Whalium.exe a échoué." }
$sha = (Get-FileHash dist\Whalium.exe -Algorithm SHA256).Hash.ToLower()

# 4. Code sur GitHub, puis la version avec l'exe
git add -A
git commit -m "Whalium $Version"
git tag "v$Version"
git push
git push origin "v$Version"
gh release create "v$Version" dist\Whalium.exe --title "Whalium $Version" --notes "$Notes`n`nsha256: $sha"

Write-Host ""
Write-Host "Whalium $Version est publié ! Les baleines installées le verront bientôt." -ForegroundColor Cyan
