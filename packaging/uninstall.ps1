#requires -Version 5.1
<#
.SYNOPSIS
    Désinstalle Clavier Visuel FR (raccourcis, dossier, données facultatives).
#>
param(
    [switch]$KeepUserData
)

$ErrorActionPreference = "Stop"
$AppName = "Clavier Visuel FR"
$InstallDir = Join-Path $env:LOCALAPPDATA "Programs\ClavierVisuel"

Get-Process -Name "ClavierVisuel" -ErrorAction SilentlyContinue | Stop-Process -Force

$links = @(
    (Join-Path ([Environment]::GetFolderPath("Programs")) "$AppName.lnk"),
    (Join-Path ([Environment]::GetFolderPath("Startup")) "$AppName.lnk"),
    (Join-Path ([Environment]::GetFolderPath("Desktop")) "$AppName.lnk")
)
foreach ($link in $links) {
    if (Test-Path $link) {
        Remove-Item -Force $link
        Write-Host "Raccourci supprimé : $link"
    }
}

$regPath = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ClavierVisuel"
if (Test-Path $regPath) { Remove-Item -Recurse -Force $regPath }

if (-not $KeepUserData) {
    $dataDir = Join-Path $env:APPDATA "ClavierVisuel"
    if (Test-Path $dataDir) {
        Remove-Item -Recurse -Force $dataDir
        Write-Host "Données utilisateur supprimées : $dataDir"
    }
}

# Le script peut se trouver dans le dossier d'installation : on remonte d'abord.
$self = $MyInvocation.MyCommand.Path
if ($self -and ($self.StartsWith($InstallDir, [System.StringComparison]::OrdinalIgnoreCase))) {
    Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile","-Command","Start-Sleep -Milliseconds 800; Remove-Item -Recurse -Force '$InstallDir'"
} elseif (Test-Path $InstallDir) {
    Remove-Item -Recurse -Force $InstallDir
}

Write-Host "Clavier Visuel FR désinstallé."
