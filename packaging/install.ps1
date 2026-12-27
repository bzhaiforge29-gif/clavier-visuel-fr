#requires -Version 5.1
<#
.SYNOPSIS
    Installe Clavier Visuel FR pour l'utilisateur courant (sans droits admin).

.DESCRIPTION
    Copie ClavierVisuel.exe dans %LOCALAPPDATA%\Programs\ClavierVisuel, crée le
    raccourci du menu Démarrer et, avec -StartWithWindows, un raccourci dans le
    dossier « Démarrage » qui lance le clavier à l'ouverture de session.

.PARAMETER Source
    Chemin de l'exécutable à installer (par défaut .\dist\ClavierVisuel.exe).

.PARAMETER StartWithWindows
    Ajoute (ou met à jour) le lancement automatique à l'ouverture de session.

.PARAMETER NoStartWithWindows
    Retire le lancement automatique s'il était présent.

.PARAMETER DesktopShortcut
    Ajoute aussi un raccourci sur le Bureau.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File packaging\install.ps1 -StartWithWindows
#>
param(
    [string]$Source = "",
    [switch]$StartWithWindows,
    [switch]$NoStartWithWindows,
    [switch]$DesktopShortcut
)

$ErrorActionPreference = "Stop"
$AppName = "Clavier Visuel FR"
$ExeName = "ClavierVisuel.exe"
$Root = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrEmpty($Source)) { $Source = Join-Path $Root "dist\$ExeName" }
if (-not (Test-Path $Source)) { throw "Exécutable introuvable : $Source (lancez d'abord packaging\build_windows.ps1)" }

$InstallDir = Join-Path $env:LOCALAPPDATA "Programs\ClavierVisuel"
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null

Write-Host "== Copie vers $InstallDir =="
$target = Join-Path $InstallDir $ExeName
if (Get-Process -Name "ClavierVisuel" -ErrorAction SilentlyContinue) {
    Write-Host "Fermeture de l'instance en cours…"
    Get-Process -Name "ClavierVisuel" -ErrorAction SilentlyContinue | Stop-Process -Force
}
Copy-Item -Force $Source $target
$iconDest = Join-Path $InstallDir "icon.ico"
$iconSrc = Join-Path $Root "assets\icon.ico"
if (Test-Path $iconSrc) { Copy-Item -Force $iconSrc $iconDest }
$readmeSrc = Join-Path $Root "README.md"
if (Test-Path $readmeSrc) { Copy-Item -Force $readmeSrc (Join-Path $InstallDir "README.md") }
# script de désinstallation
Copy-Item -Force (Join-Path $PSScriptRoot "uninstall.ps1") (Join-Path $InstallDir "uninstall.ps1") -ErrorAction SilentlyContinue

function New-Shortcut([string]$LinkPath, [string]$TargetPath, [string]$Description) {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($LinkPath)
    $shortcut.TargetPath = $TargetPath
    $shortcut.WorkingDirectory = Split-Path -Parent $TargetPath
    $shortcut.IconLocation = "$TargetPath,0"
    $shortcut.Description = $Description
    $shortcut.Save()
}

Write-Host "== Raccourci menu Démarrer =="
$startMenu = Join-Path ([Environment]::GetFolderPath("Programs")) "$AppName.lnk"
New-Shortcut $startMenu $target "Clavier virtuel AZERTY avec dictée, presse-papiers et correcteur"

if ($DesktopShortcut) {
    $desktop = Join-Path ([Environment]::GetFolderPath("Desktop")) "$AppName.lnk"
    New-Shortcut $desktop $target "Clavier virtuel AZERTY"
    Write-Host "Raccourci Bureau créé : $desktop"
}

$startupLink = Join-Path ([Environment]::GetFolderPath("Startup")) "$AppName.lnk"
if ($StartWithWindows) {
    New-Shortcut $startupLink $target "Clavier virtuel AZERTY (lancement automatique)"
    Write-Host "Lancement à l'ouverture de session activé."
}
if ($NoStartWithWindows -and (Test-Path $startupLink)) {
    Remove-Item -Force $startupLink
    Write-Host "Lancement à l'ouverture de session retiré."
}

# Entrée « Applications et fonctionnalités » (désinstallation propre)
$regPath = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ClavierVisuel"
New-Item -Force -Path $regPath | Out-Null
$sizeKb = [int]((Get-Item $target).Length / 1KB)
Set-ItemProperty -Path $regPath -Name "DisplayName" -Value $AppName
Set-ItemProperty -Path $regPath -Name "DisplayVersion" -Value "1.0.0"
Set-ItemProperty -Path $regPath -Name "Publisher" -Value "ClavierVisuel"
Set-ItemProperty -Path $regPath -Name "InstallLocation" -Value $InstallDir
Set-ItemProperty -Path $regPath -Name "DisplayIcon" -Value $target
Set-ItemProperty -Path $regPath -Name "EstimatedSize" -Value $sizeKb
Set-ItemProperty -Path $regPath -Name "UninstallString" -Value "powershell -ExecutionPolicy Bypass -File `"$InstallDir\uninstall.ps1`""
Set-ItemProperty -Path $regPath -Name "NoModify" -Value 1 -Type DWord
Set-ItemProperty -Path $regPath -Name "NoRepair" -Value 1 -Type DWord

Write-Host ""
Write-Host "Installation terminée : $target"
Write-Host "Lancez « Clavier Visuel FR » depuis le menu Démarrer."
