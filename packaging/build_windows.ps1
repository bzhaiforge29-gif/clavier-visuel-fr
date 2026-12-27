#requires -Version 5.1
<#
.SYNOPSIS
    Construit ClavierVisuel.exe (PyInstaller one-file) sur Windows.

.DESCRIPTION
    Crée un environnement virtuel de build, installe les dépendances, lance
    PyInstaller sur packaging\clavier_visuel.spec puis vérifie l'exécutable
    produit avec `ClavierVisuel.exe --self-test`.

.PARAMETER Python
    Interpréteur Python 3.11+ (par défaut : « py »). Ex. : -Python "C:\Python311\python.exe"

.PARAMETER Full
    Embarque la dictée (faster-whisper + sounddevice). Sans ce commutateur,
    l'exécutable léger affiche un message invitant à installer le moteur.

.PARAMETER Clean
    Supprime build\ et dist\ avant de reconstruire.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 -Full -Clean
#>
param(
    [string]$Python = "py",
    [switch]$Full,
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if ($Clean) {
    Remove-Item -Recurse -Force (Join-Path $Root "build"), (Join-Path $Root "dist") -ErrorAction SilentlyContinue
}

$venv = Join-Path $Root ".venv-build"
if (-not (Test-Path $venv)) {
    Write-Host "== Création de l'environnement de build =="
    if ($Python -eq "py") {
        & py -3 -m venv $venv
    } else {
        & $Python -m venv $venv
    }
    if ($LASTEXITCODE -ne 0) { throw "Impossible de créer l'environnement virtuel (Python 3.11+ requis)." }
}
$vpy = Join-Path $venv "Scripts\python.exe"

Write-Host "== Installation des dépendances =="
& $vpy -m pip install --upgrade pip
& $vpy -m pip install -r requirements.txt -r requirements-dev.txt
if ($Full) {
    & $vpy -m pip install -r requirements-dictation.txt
}

if ($Full) { $env:CLAVIER_FULL = "1" } else { $env:CLAVIER_FULL = "0" }

Write-Host "== PyInstaller =="
& $vpy -m PyInstaller --noconfirm --clean packaging\clavier_visuel.spec
if ($LASTEXITCODE -ne 0) { throw "Échec de PyInstaller." }

$exe = Join-Path $Root "dist\ClavierVisuel.exe"
if (-not (Test-Path $exe)) { throw "Exécutable introuvable : $exe" }
$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "== Exécutable produit : $exe ($size Mo) =="

Write-Host "== Vérification (--self-test) =="
$report = Join-Path $env:TEMP "clavier-visuel-selftest.json"
$proc = Start-Process -FilePath $exe -ArgumentList "--self-test", "--self-test-report", $report -Wait -PassThru
if ($proc.ExitCode -ne 0) {
    if (Test-Path $report) { Get-Content $report }
    throw "Le self-test de l'exécutable a échoué (code $($proc.ExitCode))."
}
Get-Content $report
Write-Host "== Build terminé. Pour installer : powershell -ExecutionPolicy Bypass -File packaging\install.ps1 -StartWithWindows =="
