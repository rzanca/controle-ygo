# Controle YGO + MYP — Diretrizes do Agente

## Contexto mínimo obrigatório (economia de tokens)
1. NÃO faça varredura global do repositório.
2. Leia primeiro apenas: `docs/HANDOFF.md`, `docs/SYMBOLS.md` e `docs/CONTRATOS_CSV.md` (se tocar em CSV/userscripts).
3. Abra somente os arquivos listados na tarefa atual.

## Regras inegociáveis de arquitetura
- **Stack:** Python 3.12 + FastAPI + SQLite nativo (`sqlite3`) + frontend estático em HTML/CSS/JS puro (zero Node/npm/build).
- **Precisão financeira:** todos os valores monetários no banco e na API são **inteiros em centavos** (`*_centavos`). Nunca usar float para soma/subtração de dinheiro.
- **Referência de banco testável:** sempre acessar `database.DB_PATH` via módulo (`import database` -> `database.DB_PATH`) e nunca via `from database import DB_PATH` em routers/services, para preservar o `monkeypatch` dos testes.
- **Migrações seguras:** `database.init_db()` deve sempre suportar bancos existentes via `CREATE TABLE IF NOT EXISTS` e `ALTER TABLE` condicional (`PRAGMA table_info`). Nunca exigir apagar `estoque_ygo.db`.
- **Contratos MYP/Yugipedia:** nunca renomear colunas de CSV ou chaves de payload usadas pelos userscripts sem atualizar `docs/CONTRATOS_CSV.md` e `userscripts/`.
- **Tamanho de arquivo:** alvo de 150–350 linhas por arquivo de código. Não concentrar múltiplos domínios no mesmo arquivo.
- **Privacidade:** nunca ler, modificar ou commitar `estoque_ygo.db` ou arquivos `.csv` reais da raiz.

## Regras de código e frontend
- Preservar URLs `/api/*` existentes durante refatorações.
- Alterar apenas `observacao` em `estoque_itens` NÃO pode marcar `sincronizado_myp = 0`.
- Em `static/`, manter UI dark mode compacta, sem bibliotecas externas/CDN (100% offline).

## Definição de Pronto (DoD)
Antes de encerrar qualquer tarefa:
1. Rodar `.\.venv\Scripts\python.exe .\scripts\verify_ygo.py` e garantir 100% de aprovação (a auditoria de handlers inline já roda automaticamente no `[3/5]` do `verify_ygo.py`, dispensando comandos extras ad-hoc).
   - **NUNCA invocar `powershell -File` aninhado para rodar verificações** (evita bloqueio de perfil OneDrive e travamento de *Background Task* no Windows); caso rode algum `.ps1` excepcionalmente, usar sempre `-NoProfile -NonInteractive -InputFormat None`.
2. Atualizar `docs/HANDOFF.md` (máximo 5 linhas) e marcar a tarefa concluída em `docs/BACKLOG.md`.
3. Responder de forma concisa: arquivos alterados, testes executados e eventual impacto em contrato.
