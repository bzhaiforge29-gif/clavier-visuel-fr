# Lance le clavier depuis les sources (Windows).
# Prérequis : Python 3.11+ et les dépendances (requirements.txt, requirements-dictation.txt optionnel).
param()
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)
if (Test-Path ".venv\Scripts\python.exe") {
    & ".venv\Scripts\python.exe" -m app @args
} else {
    & py -3 -m app @args
}
