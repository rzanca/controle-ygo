# Prompt Cirúrgico — REF-02 (Colar no Antigravity)

Siga estritamente `GEMINI.md`. Leia apenas `docs/HANDOFF.md`, `docs/SYMBOLS.md`, `static/index.html` e `static/app.js`.

## Objetivo (REF-02)
Extrair o CSS de `static/index.html` para `static/styles.css` e fatiar `static/app.js` em ES Modules nativos dentro de `static/js/` (zero npm/build), mantendo **100% do visual, comportamento e handlers da interface funcionando**.

## Estrutura alvo
- `static/styles.css`: todo o bloco `<style>` extraído de `static/index.html`.
- `static/index.html`: link para `/static/styles.css` e `<script type="module" src="/static/js/main.js"></script>` (remover `static/app.js` após migrar).
- `static/js/state.js`: estado compartilhado (caches, carrinho, seleção atual) e constantes (`OPCOES_PADRAO`, `FORMA_PGTO_LABEL`).
- `static/js/api.js`: `api()`, `toast()`, `esc()`, `codigoCurto()`, `fmtBRL()`, `fmtNumInput()`, `parseBRL()`.
- `static/js/dashboard.js`: carregamento do Dashboard e atalho `irParaSemPreco()`.
- `static/js/estoque.js`: coleções, tabela de estoque, edição inline, precificação em lote, modal `+Var`, exportação MYP e log rápido.
- `static/js/importar.js`: upload CSV, reconciliação Yugipedia, conciliação Estoque MYP e histórico de `sync_logs`.
- `static/js/clientes.js`: CRUD de clientes, modal de cliente e sincronização dos selects.
- `static/js/vendas.js`: nova venda, busca/carrinho, filtros de histórico, modal de detalhes, WhatsApp e estorno.
- `static/js/financeiro.js`: compras de estoque e despesas operacionais.
- `static/js/main.js`: navegação entre abas (`abrirTab`), boot inicial e registro explícito em `window` de **todas** as funções chamadas via atributos inline (`onclick`, `onchange`, `oninput`) presentes no HTML e nos templates JS.

## Restrições obrigatórias (CRÍTICO)
1. NÃO alterar backend Python (`app.py`, `routers/`, `services/`, `database.py`) nem `userscripts/`.
2. **Zero quebra de handler inline:** como módulos ES não expõem funções no escopo global, faça uma auditoria automática (via pequeno comando Python) cruzando todos os nomes de funções chamados em `onclick="..."`, `onchange="..."` e `oninput="..."` em `static/index.html` e `static/js/*.js` contra o objeto registrado em `window` em `static/js/main.js`. Nenhum handler pode ficar de fora.
3. Confirme que `node --check` (se disponível) ou validação de sintaxe passa em todos os arquivos `.js` (lembrando que `node --check` em `.js` com `import/export` pode exigir checagem de módulo — se falhar no `verify_ygo.ps1`, ajuste a etapa `[2/4]` do `verify_ygo.ps1` para validar módulos corretamente sem desabilitar o check).
4. Execute `powershell -ExecutionPolicy Bypass -File .\scripts\verify_ygo.ps1` e garanta saída `0`.
5. Atualize `docs/HANDOFF.md` e marque `REF-02` como `[x]` em `docs/BACKLOG.md`.