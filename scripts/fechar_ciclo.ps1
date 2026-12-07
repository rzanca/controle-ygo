param(
    [string]$Mensagem = "",
    [switch]$AbrirBundle
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# 1) Roda verificacao completa + rebuild dos bundles NotebookLM
& (Join-Path $PSScriptRoot "verify_ygo.ps1")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# 2) Se tiver Git, valida que nenhum .db ou .csv da raiz vazou
if (Test-Path ".git") {
    $status = @(git status --porcelain | Where-Object { $_.Trim() -ne "" })
    $vazados = @($status | Where-Object { $_ -match '\.db$' -or $_ -match '^.. [^/\\]+\.csv$' })
    if ($vazados.Count -gt 0) {
        $lista = $vazados -join "`n"
        Write-Error "ABORTADO: arquivos de dados (.db ou .csv da raiz) apareceram no git status:`n$lista"
        exit 1
    }

    if ($Mensagem.Trim() -ne "") {
        if ($status.Count -gt 0) {
            git add -A
            git commit -m $Mensagem
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            Write-Host "Commit criado: $Mensagem" -ForegroundColor Green
        } else {
            Write-Host "Nenhuma alteracao pendente para commitar." -ForegroundColor Yellow
        }
    } else {
        Write-Host 'Git status limpo de dados sensiveis. (Passe -Mensagem "..." para commitar automaticamente)' -ForegroundColor Cyan
        git status -s
    }
}

if ($AbrirBundle) {
    Start-Process explorer.exe (Join-Path $Root "notebooklm_bundle")
}