# Relatório Autônomo — Fase 5 (`feat/fase5-autonomo`)

## Etapa 0 — Hotfix Pré-YGO-20
- **Commit:** `060d0a6` (`fix: entrada rapida no modal +Var, preservacao de pagina/scroll e trava de raridade PT/EN no userscript MYP`)
- **Testes:** 53 passando.
- **Resumo:** Entrada rápida via preset de sessão no modal `+Var`, preservação de página/scroll em `carregarItensColecao` e trava estrita de select (`ERRO_SELECT_NAO_ENCONTRADO`) no userscript MYP.

## Etapa 1 — `YGO-20`: Fundação Multi-Jogo (`YGO` + `PKM`)
- **Arquivos alterados:** `database.py`, `schemas.py`, `routers/importacao.py`, `routers/colecoes.py`, `routers/estoque.py`, `routers/estoque_lote.py`, `routers/financeiro.py`, `services/classificador_pastas.py`, `services/dashboard_insights.py`, `services/decklist_match.py`, `services/radar_precos.py`, `userscripts/myp_assistido.user.js` (v1.8), `docs/CONTRATOS_CSV.md`, `static/index.html`, `static/js/api.js`, `static/js/estoque.js`, `static/js/estoque_grid.js`, `static/js/estoque_classificador.js`, `static/js/dashboard.js`, `static/js/importar.js`, `static/js/main.js`, `tests/test_multi_jogo.py`, `tests/test_lote_estoque.py`.
- **Decisões técnicas:**
  - `colecoes.jogo` criado com migração idempotente default `'YGO'` e promoção automática para `'PKM'` ao importar códigos `pokemon_*` ou `jogo_manual='PKM'`.
  - Regras do Auto-Classificador isoladas por jogo (`regras_pastas_v1` e `regras_pastas_pkm_v1`) com extração de sigla `PBL` para `pokemon_pbl_001/084`.
  - Casador de Lista estendido para formato PTCGL/Limitless (`3 Charizard ex OBF 125`) e nomes bilíngues `EN / PT`.
- **Testes:** 57 passando (4 novos em `tests/test_multi_jogo.py`).

## Etapa 2 — `YGO-21`: Compras & Despesas v2
- **Arquivos alterados:** `database.py`, `schemas.py`, `services/compras.py`, `routers/financeiro.py`, `static/index.html`, `static/js/financeiro.js`, `static/js/svg_charts.js`, `static/js/main.js`, `tests/test_compras_despesas.py`.
- **Decisões técnicas:**
  - Tabela `compra_itens` + colunas aditivas em `compras_lotes` (`fornecedor`, `frete_centavos`, `desconto_centavos`, `jogo`) mantendo 100% de retrocompatibilidade com compras legadas.
  - Rateio proporcional com `Decimal` + `ROUND_HALF_UP` ajustando o último item para fechar exatamente `valor_total_centavos`, integrado em `roi_colecoes` de `GET /api/dashboard`.
  - Removido `#dash-jogo` duplicado que existia na aba Financeiro, substituído por `#fin-jogo`.
- **Testes:** 60 passando (3 novos em `tests/test_compras_despesas.py`).
