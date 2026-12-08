# Prompt Cirúrgico — YGO-04 (Colar no Antigravity)

Siga estritamente `GEMINI.md`. Leia apenas `docs/HANDOFF.md`, `docs/SYMBOLS.md`, `app.py` e `database.py`.

## Objetivo (YGO-04)
Implementar backup automático diário rotativo do SQLite (mantendo os últimos 14 snapshots automáticos em `backups/`) usando a API nativa `sqlite3.Connection.backup()`, com rotas para consultar snapshots e disparar backup manual seguro.

## Especificação técnica
1. **Novo serviço `services/backup.py`:**
   - Função `obter_dir_backups(db_path: Path | None = None) -> Path`: retorna `(db_path or database.DB_PATH).parent / "backups"` (garante isolamento total nos testes com `tmp_path`).
   - Função `executar_backup_sqlite(destino: Path, origem: Path | None = None) -> Path`: abre `sqlite3.connect` na origem e no destino, executa `src.backup(dst)` e fecha explicitamente ambas as conexões em bloco `finally` (obrigatório no Windows para evitar `WinError 32`).
   - Função `garantir_backup_diario(manter: int = 14, db_path: Path | None = None) -> dict`:
     - Se o arquivo do banco ainda não existir, retorna `{"criado": False, "motivo": "db_inexistente"}`.
     - Nome padrão diário: `auto_estoque_ygo_YYYY-MM-DD.db`.
     - Se o snapshot de hoje já existir, não sobrescreve nem duplica (`{"criado": False, "arquivo": ...}`).
     - Após criar, rotaciona removendo apenas arquivos antigos que casem com `auto_estoque_ygo_*.db` excedentes a `manter` (nunca apagar backups manuais com outros prefixos, como `estoque_ygo_pre_infra_*`).
   - Função `criar_backup_manual(db_path: Path | None = None) -> dict`: cria `manual_estoque_ygo_YYYY-MM-DD_HHMMSS.db` usando `executar_backup_sqlite`.
   - Função `listar_backups(db_path: Path | None = None) -> list[dict]`: retorna lista ordenada do mais recente para o mais antigo (`nome`, `tipo` (`AUTO`/`MANUAL`), `tamanho_bytes`, `modificado_em`).
2. **Integração em `app.py`:**
   - No startup (após `database.init_db()`), chamar `garantir_backup_diario()` dentro de um `try/except` que não derrube o servidor em caso de erro de I/O.
   - Adicionar rotas enxutas:
     - `GET /api/backups`: retorna a lista de snapshots locais.
     - `POST /api/backups/agora`: executa `criar_backup_manual()` e retorna os metadados do arquivo criado.
   - Manter `GET /api/backup` existente (download direto do `.db`) inalterado.
3. **Testes em `tests/test_backup.py`:**
   - Testar criação do snapshot diário e idempotência (chamar 2x no mesmo dia não cria duplicata).
   - Testar integridade do `.db` copiado (abrir com `sqlite3` e confirmar tabela `colecoes`).
   - Testar rotação: simular 17 arquivos `auto_estoque_ygo_*.db` + 1 arquivo `estoque_ygo_pre_infra_20261207.db`, rodar `garantir_backup_diario(manter=14)` e confirmar que restam exatamente 14 automáticos (os mais recentes) e o backup manual `pre_infra` permanece intacto.
   - Testar `GET /api/backups` e `POST /api/backups/agora` via `client`.

## Restrições obrigatórias
1. NÃO alterar `static/` nem `userscripts/` nesta tarefa.
2. Nunca tocar no `estoque_ygo.db` ou na pasta `backups/` real da raiz durante os testes.
3. Rodar `powershell -ExecutionPolicy Bypass -File .\scripts\verify_ygo.ps1` e garantir exit code `0`.
4. Atualizar `docs/HANDOFF.md` e marcar `YGO-04` como `[x]` em `docs/BACKLOG.md`.