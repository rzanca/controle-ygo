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

## Etapa 3 — `YGO-22`: Redesenho UX de Vendas, Casar Lista e Reservas
- **Arquivos alterados:** `schemas.py`, `routers/reservas.py`, `static/styles.css`, `static/index.html`, `static/js/vendas.js`, `static/js/vendas_pdv.js`, `static/js/vendas_historico.js`, `static/js/vendas_myp.js`, `static/js/decklist.js`, `static/js/reservas.js`, `static/js/main.js`, `tests/test_vendas_caixa.py`.
- **Decisões técnicas:**
  - `vendas.js` (651 linhas) fatiado em módulos especializados (`vendas_pdv.js`, `vendas_historico.js`, `vendas_myp.js`) mantendo re-exports em `vendas.js`.
  - PDV em 2 colunas com sidebar sticky, navegação por teclado (`↑`/`↓`/`Enter`/`Esc`) na busca de cartas e resumo financeiro destacado.
  - `PATCH /api/reservas/{id}` suporta `estender_dias` (`+3d`) e edição atômica de `itens` somente para reservas `ATIVA`.
- **Testes:** 61 passando (1 novo em `tests/test_vendas_caixa.py`).

## Etapa 4 — `YGO-23A`: Cliente Completo + API Melhor Envio v2
- **Arquivos alterados:** `database.py`, `schemas.py`, `app.py`, `routers/clientes.py`, `routers/envios.py`, `services/melhor_envio.py`, `services/pedido_myp.py`, `static/index.html`, `static/js/clientes.js`, `static/js/envios.js`, `static/js/main.js`, `tests/test_melhor_envio.py`.
- **Decisões técnicas:**
  - Campos de endereço/CPF adicionados em `clientes` e de rastreio/ME em `vendas` via `ALTER TABLE` condicional, sem expor dados sensíveis em `/api/vendas/exportar-csv`.
  - Cliente HTTP 100% stdlib (`urllib.request`) em `services/melhor_envio.py` com mascaramento de token e Declaração de Conteúdo automática (`non_commercial: True`).
- **Testes:** 63 passando (2 novos em `tests/test_melhor_envio.py`).

## Etapa 5 — `YGO-24`: Apoio Rápido de Preço na LigaYugioh
- **Arquivos alterados:** `static/js/liga_ygo.js`, `static/js/estoque_grid.js`, `static/js/radar_precos.js`, `static/js/main.js`, `tests/test_multi_jogo.py`.
- **Decisões técnicas:**
  - URL externa isolada exclusivamente em `static/js/liga_ygo.js` para manter `/`, `styles.css` e `estoque_grid.js` 100% livres de `http://`/`https://`.
  - Botão `Liga` exibido apenas para cartas YGO no Estoque (delegação `data-action="consultar-liga"`) e no Radar de Preços.
- **Testes:** 64 passando (1 novo em `tests/test_multi_jogo.py`).

## Resumo da Sessão Autônoma
- **Branch:** `feat/fase5-autonomo`
- **Etapas concluídas:** Etapa 0 (`060d0a6`), Etapa 1 (`2443a6a`), Etapa 2 (`d82fb6c`), Etapa 3 (`d58496c`), Etapa 4 (`60e1a81`) e Etapa 5 (commit final).
- **Checklist de validação manual pós-retorno:**
  1. Testar no navegador o fluxo Pokémon (`idmarca=2`) com `userscripts/myp_assistido.user.js` v1.8.
  2. Configurar token Sandbox/Produção e CEP do remetente em *Config. Melhor Envio* (Histórico de Vendas) e simular uma cotação.
  3. Validar atalho `Liga` em uma carta YGO no Estoque e no Radar de Preços.
  4. Quando tiver o HTML real de `#comprador-box` em `/pedido/<id>`, seguir com `YGO-23B`.
