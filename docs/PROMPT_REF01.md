# Prompt Cirúrgico — REF-01 (Colar no Antigravity)

Siga estritamente `GEMINI.md`. Leia apenas `docs/HANDOFF.md`, `docs/SYMBOLS.md`, `app.py` e `database.py`.

## Objetivo (REF-01)
Fatiar o monolito `app.py` em módulos coesos por domínio, mantendo **100% das rotas `/api/*`, contratos JSON/CSV e comportamento idênticos**.

## Estrutura alvo
- `schemas.py`: todos os modelos Pydantic.
- `services/myp_diff.py`: lógica de match em 4 níveis do estoque MYP.
- `services/yugipedia_match.py`: função `analisar_yugipedia_preview` e utilitários de reconciliação.
- `services/precificacao.py`: regra de precificação em lote (usando `Decimal` e centavos inteiros).
- `routers/colecoes.py`: `/api/colecoes`, `/api/colecoes/{id}/itens`, `/exportar-myp`, `/marcar-sincronizado`, `/api/sync-logs`.
- `routers/importacao.py`: `/api/importar/csv`, `/api/importar/yugipedia/aplicar`, `/api/importar/estoque/aplicar`.
- `routers/estoque.py`: `/api/estoque`, `/api/estoque/{id}`, `/api/estoque/busca`, `/api/colecoes/{id}/precificar-lote`.
- `routers/clientes.py`: `/api/clientes` e `/api/clientes/{id}`.
- `routers/vendas.py`: `/api/vendas`, `/api/vendas/exportar-csv`, `/api/vendas/{id}`.
- `routers/financeiro.py`: `/api/compras`, `/api/despesas`, `/api/dashboard`.
- `app.py`: enxuto (~40 linhas), apenas instância `FastAPI`, static mount, `init_db()`, exception handler, `/` e `/api/backup`, e `include_router(...)`.

## Restrições obrigatórias
1. NÃO alterar `static/index.html`, `static/app.js`, `userscripts/` nem schema do banco.
2. Em todos os routers/services, acesse `database.DB_PATH` via `import database` (nunca `from database import DB_PATH`) para manter o `monkeypatch` de `tests/conftest.py` funcional.
3. Ao finalizar, execute `powershell -ExecutionPolicy Bypass -File .\scripts\verify_ygo.ps1` e só conclua se todos os passos passarem com 0 erros.
4. Atualize `docs/HANDOFF.md` e marque `REF-01` como `[x]` em `docs/BACKLOG.md`.
