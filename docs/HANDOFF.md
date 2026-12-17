# HANDOFF — Controle YGO + MYP

- **Data:** 2026-12-16
- **Estado:** V1.5 operacional em produção local (`http://127.0.0.1:8000`) com banco real `estoque_ygo.db`.
- **Userscripts ativos:** `userscripts/myp_assistido.user.js` (v1.7.1) e `userscripts/yugipedia_export.user.js` (v1.1).

## O que já está pronto e validado
- Importação MYP (Catálogo, Opções, Estoque com match em 4 níveis e Log de Confirmação).
- Reconciliação Yugipedia com suporte a sufixos (`P1` / `Extended Art`) e mapeamento de raridades novas.
- Estoque por coleção com dropdowns (`idioma`, `qualidade`, `raridade`, `status`), precificação em lote e observação por carta.
- Vendas com sub-abas (Nova Venda, Histórico com filtros + export CSV + WhatsApp, Clientes), desconto, forma e status de pagamento (`PAGO` / `PENDENTE`).
- Financeiro (Compras de selados, Despesas operacionais, Dashboard CNPJ/ROI).
- **REF-01 concluída:** `app.py` fatiado em `schemas.py`, `services/` (`myp_diff.py`, `yugipedia_match.py`, `precificacao.py`) e `routers/` (`colecoes.py`, `importacao.py`, `estoque.py`, `clientes.py`, `vendas.py`, `financeiro.py`).
- **REF-02 concluída:** CSS extraído para `static/styles.css` e `static/app.js` fatiado em ES Modules nativos em `static/js/` (`state.js`, `api.js`, `dashboard.js`, `estoque.js`, `importar.js`, `clientes.js`, `vendas.js`, `financeiro.js`, `main.js`).

- **REF-03 concluída:** suíte ampliada com `tests/test_reconciliacao.py` e `tests/test_vendas_caixa.py` (10 testes passando).
- **YGO-04 concluída:** backup automático diário rotativo em `services/backup.py` (14 snapshots `auto_estoque_ygo_*.db` via `sqlite3.backup`), integrado ao startup em `app.py` e rotas `GET /api/backups` + `POST /api/backups/agora` (14 testes passando).
- **YGO-02 concluída:** Relatório Mensal Consolidado MEI em `services/relatorio_mensal.py` e `routers/financeiro.py` (`GET /api/financeiro/relatorio-mensal` e `/csv`), painel no Dashboard (`static/js/dashboard.js`, `@media print` em `static/styles.css`) e testes em `tests/test_vendas_caixa.py` (15 testes passando).
- **YGO-05 concluída:** Ergonomia e UI/UX (`GET /api/estoque/pastas`, `GET /api/resumo-badges`, filtro `?mes=` em `/api/compras` e `/api/despesas`, largura fluida 1680px/96vw, badges na navbar, `comBotaoCarregando`, `confirm()` em exclusões, autocomplete `dl-pastas`, dropzone CSV, ordenação na tabela de estoque, atalhos `Esc`/`/`/`Enter` e totais em Compras/Despesas; 16 testes passando).
- **YGO-06 concluída:** Visão Global (`GET /api/estoque/global` + modo `__ALL__`) e Radar de Defasagem de Preços (`services/radar_precos.py`, `GET /api/estoque/radar-precos`, `POST /api/estoque/reprecificar-selecionados`, `static/js/radar_precos.js`; 19 testes passando).
- **YGO-10 concluída:** Importador de Pedido MYP em 1 clique (`userscripts/myp_assistido.user.js` v1.7, `services/pedido_myp.py`, `POST /api/vendas/importar-pedido-myp`, modal em Nova Venda, `docs/CONTRATOS_CSV.md` seção 7; 20 testes passando).
- **YGO-07 concluída:** Casador de Lista / Wantlist (`services/decklist_match.py`, `POST /api/estoque/casar-lista`, sub-aba `Casar Lista` em `static/js/decklist.js` com suporte a `.txt`/`.ydk`, orçamento WhatsApp e envio ao carrinho de Nova Venda; 22 testes passando).
- **YGO-08 concluída:** Reservas e Orçamentos com validade (`reservas`/`reserva_itens` em `database.py`, `routers/reservas.py`, trava visual `Res: X` no estoque/busca, badges e conversão em 1 clique para Nova Venda em `static/js/reservas.js`; 24 testes passando).
- **YGO-09 concluída:** Picking List ordenada (`Pasta → Coleção → Código`) e Comprovante p/ Cliente para Vendas e Reservas (`services/picking.py`, `GET /api/vendas|reservas/{id}/picking`, modal `#modal-picking` em `static/js/picking.js` com seletor `A4` vs `80mm` e `@media print` isolado; 26 testes passando).
- **YGO-11 concluída:** Match `P1` sem linha separada + flag `fantasma_myp` em `services/yugipedia_match.py`, importação em lote `POST /api/importar/lote` em `routers/importacao.py`, dropzone multi-arquivo + filtro/alerta `0 ofertas MYP` no frontend (`static/js/importar.js`, `static/js/estoque.js`).
- **YGO-12 concluída:** Motor da Grade de Estoque extraído para `static/js/estoque_grid.js` com paginação local (50/100/200), delegação no `#est-tbody`, Read-View click-to-edit (`Idioma`/`Qualidade`/`Raridade`/`Status`), `inputmode`, navegação `Enter`/`Shift+Enter`/`Esc`, pulso verde inline (`.cell-saved-ok`) e empty states (29 testes passando).
- **YGO-13 concluída:** Preset de Sessão (`0 → N`) em `static/js/estoque_preset.js` com `sessionStorage` (`ygo_preset_sessao_v1`), pílula ativa `#est-preset-pilula` visível mesmo com painel `#est-preset-panel` recolhido, fluxo unificado `alterarQuantidadeItem` (`+` e digitação direta) com trava `P1`/`0 ofertas MYP`, e cobertura em `tests/test_lote_estoque.py` (34 testes passando).
- **YGO-14 concluída:** Filtros facetados retráteis, chips removíveis, 6 Visões Salvas nativas + presets customizados em `localStorage` (`ygo_filtros_presets_v1`), persistência em hash `#estoque?...`, atalho `f` e `abrirEstoqueComPreset` em `static/js/estoque_filtros.js` (35 testes passando).
- **YGO-15 concluída:** Edição em Lote contextual (`services/lote_estoque.py`, `routers/estoque_lote.py`, `static/js/estoque_lote.js`, tabela `lote_undo_snapshot` em `database.py`) com seleção `Shift+Clique`, barra flutuante, Dry-Run, preservação de `sincronizado_myp` para `observacao`, commit `BEGIN IMMEDIATE` e Undo 1 passo com detecção `409 Conflict` (42 testes passando).
- **YGO-16 concluída:** Auto-Classificador determinístico de pastas (`services/classificador_pastas.py`, `routers/estoque_lote.py`, `static/js/estoque_classificador.js`, tabela `app_config` em `database.py`) com 4 regras editáveis (*First-Match-Wins*), `{SET}` via código da carta, revisão agrupada, preservação de `sincronizado_myp` e integração com `lote_undo_snapshot` (46 testes passando).
- **YGO-17 concluída:** Dashboard Acionável + Aging real via `entrada_estoque_em` (`database.py`, `services/dashboard_insights.py`, `GET /api/dashboard/insights`, `static/js/svg_charts.js`, `static/js/dashboard.js`) com Fila de Ação clicável, Concentração de Capital por faixa, Aging (`0–30d`/`31–90d`/`90+`) e 2 gráficos SVG inline opcionais em `<details>` ocultos em `@media print` (49 testes passando).
- **YGO-19 concluída:** Edição em Lote de `entrada_estoque_em` (`schemas.py`, `services/lote_estoque.py`, `GET /api/compras?colecao_id=`, `static/index.html`, `static/js/estoque_lote.js`, `static/js/main.js`) com atalho para compras lançadas, Dry-Run, Undo e preservação de `sincronizado_myp` (52 testes passando).
- **Hotfix concluído:** Entrada Rápida integrada ao modal `+Var` (`#mv-preset-aviso`), preservação de página e scroll em `carregarItensColecao` (variante, precificação, lote e classificador), e `userscripts/myp_assistido.user.js` v1.7.1 com aliases PT↔EN (`ALIASES_RARIDADE_MYP`) e trava `ERRO_SELECT_NAO_ENCONTRADO` (53 testes passando).
- **YGO-20 concluída:** Fundação Multi-Jogo (`YGO` + `PKM`) em `colecoes` (`jogo`), importação (`jogo_manual` + autodetecção `pokemon_`), filtros `?jogo=` em estoque/radar/dashboard, classificador com regras separadas YGO/PKM, Casador de Lista PTCGL/Limitless e `userscripts/myp_assistido.user.js` v1.8 (57 testes passando).
- **YGO-21 concluída:** Compras & Despesas v2 com `compra_itens` Pai/Filho, `services/compras.py` (rateio exato em centavos com `Decimal`/`ROUND_HALF_UP` integrado ao ROI em `/api/dashboard`), `PATCH`/`duplicar`/filtros em compras e despesas, `/api/financeiro/resumo-graficos` e 2 SVGs em `<details>` (60 testes passando).
- **YGO-22 concluída:** Redesenho UX de Vendas (PDV 2 colunas com navegação por teclado e `vendas.js` fatiado em `vendas_pdv.js`/`vendas_historico.js`/`vendas_myp.js`), Casar Lista 2 colunas com abas `Disponíveis`/`Faltantes` + copiar faltantes, e Reservas com prorrogação `+3d` e edição de itens em `PATCH /api/reservas/{id}` (61 testes passando).
- **YGO-23A concluída:** Cadastro completo de cliente (`cpf`, `email`, endereço) + integração API Melhor Envio v2 em `services/melhor_envio.py` (stdlib `urllib.request`) e `routers/envios.py` (config com token mascarado, cotação, carrinho com Declaração de Conteúdo `non_commercial: True` e rastreio manual/ME) + UI em `static/js/envios.js` (63 testes passando).

## Estado da Fase 2
- Fase 2 (Refatoração Modular e Cobertura de Testes) encerrada; Fase 3 em andamento (`YGO-04` e `YGO-02` concluídas).

## Próxima tarefa imediata
- **YGO-18** *(opcional)* em `docs/BACKLOG.md` (Paleta de comandos `Ctrl+K` em `<dialog>` nativo).
