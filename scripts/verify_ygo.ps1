$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        $Py = $cmd.Source
    } else {
        Write-Error "Python nao encontrado (.venv\Scripts\python.exe ou PATH)."
        exit 1
    }
}

& $Py (Join-Path $PSScriptRoot "verify_ygo.py")
if ($LASTEXITCODE -ne 0) {
    Write-Error "Verificacao falhou com codigo $LASTEXITCODE."
    exit $LASTEXITCODE
}

exit 0
