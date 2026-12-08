$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    Write-Error "Ambiente virtual .venv nao encontrado. Execute iniciar.bat ou bootstrap_infra.py primeiro."
    exit 1
}

Write-Host "[1/4] Verificando sintaxe Python..." -ForegroundColor Cyan
$pyFiles = Get-ChildItem -Recurse -Filter *.py | Where-Object {
    $_.FullName -notmatch "\\(\.venv|__pycache__|\.pytest_cache)\\"
}
foreach ($f in $pyFiles) {
    & $Py -m py_compile $f.FullName
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "[2/4] Verificando sintaxe JS (se Node estiver instalado)..." -ForegroundColor Cyan
$node = Get-Command node -ErrorAction SilentlyContinue
if ($node) {
    $jsFiles = Get-ChildItem -Recurse -Filter *.js | Where-Object {
        $_.FullName -notmatch "\\(\.venv|notebooklm_bundle)\\"
    }
    foreach ($f in $jsFiles) {
        & node --check $f.FullName
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
} else {
    Write-Host "   Node nao encontrado - pulando check JS." -ForegroundColor DarkGray
}

Write-Host "[3/4] Rodando suite de testes (banco temporario isolado)..." -ForegroundColor Cyan
& $Py -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[4/4] Atualizando docs/SYMBOLS.md e notebooklm_bundle/..." -ForegroundColor Cyan
& $Py scripts\build_context.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "TUDO OK! Pronto para commit ou upload no NotebookLM." -ForegroundColor Green
