# BACKLOG — Controle YGO + MYP

## Fase 2 — Refatoração Modular (prioridade imediata)
- [x] **REF-01:** Extrair `schemas.py`, `services/` (`myp_diff.py`, `yugipedia_match.py`, `precificacao.py`) e `routers/` (`colecoes.py`, `importacao.py`, `estoque.py`, `vendas.py`, `clientes.py`, `financeiro.py`) mantendo todas as rotas `/api/*` e passando `verify_ygo.ps1`.
- [x] **REF-02:** Extrair `static/styles.css` do `index.html` e dividir `static/app.js` em `static/js/*.js` (ES Modules) sem quebrar handlers da interface.
- [x] **REF-03:** Ampliar suíte de testes (`test_reconciliacao.py` e `test_vendas_caixa.py`) cobrindo exportação CSV de vendas, filtros de histórico e edge cases de `ZERAR`.

## Fase 3 — Evolução V2

### Base Concluída
- [x] **YGO-04:** Backup automático diário rotativo (14 snapshots em `backups/`).
- [x] **YGO-02:** Relatório mensal consolidado para MEI/CNPJ + exportação CSV e impressão PDF.

### Onda 1 — Ergonomia, Visão Global e Proteção de Margem
- [x] **YGO-05:** Melhorias pontuais de UI/UX (largura fluida, confirmações e trava anti-duplo-clique, autocomplete de pastas, drag-and-drop CSV, ordenação de tabela, atalhos `Esc`/`/`/`Enter`, badges vivos na navbar, filtro de mês e totais em Compras/Despesas).
- [x] **YGO-06:** Visão Global de Estoque ("Todas as coleções") + Radar de Defasagem de Preços (-10% / +30% sobre Mín MYP) com reprecificação seletiva.

### Onda 2 — Fluxo Comercial e Separação
- [x] **YGO-07:** Casador de Lista / Decklist (texto livre ou `.ydk` → cruza estoque global → orçamento WhatsApp + envio para carrinho de Nova Venda).
- [x] **YGO-08:** Reservas e Orçamentos com validade (segura estoque sem contaminar faturamento MEI, com conversão em 1 clique para Venda).
- [x] **YGO-09:** Picking List ordenada por Pasta/Coleção/Código + comprovante pronto para bobina térmica 80mm e A4.

### Onda 3 — Automação de Entrada Online
- [x] **YGO-10:** Importador de Pedido MYP em 1 clique (`userscripts/myp_assistido.user.js` → colar pedido em Nova Venda usando HTML real de venda como referência).
- [x] **YGO-11:** Match Yugipedia `P1` sem linha separada + alerta/filtro `0 ofertas MYP` (`fantasma_myp`) + Importação em Lote (`POST /api/importar/lote`) com ordenação automática e fila visual na dropzone.

### Estacionados (pós-Onda 3)
- [ ] **YGO-01:** Controle de trocas / entrada de avulsas como parte do pagamento.
- [ ] **YGO-03:** Consulta rápida no celular (HTML offline ou rota `/mobile` via LAN/Tailscale).

## Fase 4 — Evolução V3 (Escala, Lote, Filtros e Dashboard)
- [x] **YGO-12:** Motor da Grade de Estoque (Paginação local 50/100/200 + Delegação de eventos + Read-View + `inputmode` + pulso verde inline + empty states).
- [x] **YGO-13:** Preset de Sessão para entrada rápida de caixas/latas (transição `0 → N`).
- [x] **YGO-14:** Filtros facetados retráteis, chips removíveis e 6 Visões Salvas (+ presets customizados em `localStorage`).
- [x] **YGO-15:** Edição em Lote contextual (barra flutuante + `Shift+Clique` + Dry-Run + Undo 1 passo em SQLite).
- [x] **YGO-16:** Auto-Classificador determinístico de pastas (regras editáveis com raridades reais MYP e `{SET}`).
- [x] **YGO-17:** Dashboard acionável (Fila de Ação, Concentração de Capital, Aging via `entrada_estoque_em` e 2 gráficos SVG opcionais em `<details>`).
- [ ] **YGO-18:** *(Opcional)* Paleta de comandos `Ctrl+K` em `<dialog>` nativo.

## Fase 5 — Escala Comercial, Multi-Jogo (Pokémon) e Integrações
- [x] **YGO-19:** Edição em lote de `entrada_estoque_em` (Aging retroativo a partir de compras antigas, com Dry-Run e Undo).
- [x] **YGO-20:** Fundação Multi-Jogo (`YGO` + `PKM`) em `colecoes`, filtros globais/Dashboard, auto-classificador por jogo e `myp_assistido.user.js` compatível com Pokémon.
- [x] **YGO-21:** Compras & Despesas v2 (edição `PATCH`, Compra Pai/Filho com rateio de frete no ROI por coleção, duplicação rápida, filtros e gráficos SVG em `<details>`).
- [x] **YGO-22:** Redesenho UX de Vendas (layout PDV 2 colunas + fatiamento de `vendas.js`), revisão de Casar Lista (`Disponíveis` vs. `Faltantes` + copiar faltantes) e Reservas (edição de itens + prorrogação `+3 dias`).
- [x] **YGO-23A:** Cadastro completo de cliente (local) + integração API Melhor Envio v2 (cotação, carrinho com Declaração de Conteúdo e rastreio).
- [x] **YGO-23B:** Captura automática de endereço/CPF no HTML real de `/pedido/<id>` do MYP (`#comprador-box`) no `userscripts/myp_assistido.user.js`.
- [x] **YGO-24:** Apoio rápido de preço na LigaYugioh para Hits (atalho assistido sem scraping backend, preparando terreno para futuro canal com CNPJ).
- [x] **YGO-25:** Precificação Inteligente v2 + Coletor de Livro de Ofertas MYP (`catalogo_livro_ofertas`, travas multi-raridade/premium/manuais/queda máxima, tiers, Dry-Run + Undo, Radar com livro/liquidez/spike e `myp_assistido.user.js` v2.0.0).

## Fase 6 — Ponte Direta (Violentmonkey ↔ FastAPI)
- [x] **YGO-26:** Fundação de segurança da ponte (`X-YGO-Bridge-Token`, CORS restrito, backup pré-mutação `pre_bridge_estoque_ygo_*`, `bridge_inbox`, `bridge_jobs`).
- [x] **YGO-27:** Endpoints MYP diretos (sincronizar coleção, pendentes linha-a-linha com `CONFLITO_ID_ESTOQUE`, fila de cotação e livro de ofertas).
- [x] **YGO-28:** Ponte direta Yugipedia (auto-detecção + vínculo manual), pedidos MYP (inbox/update), conferência de status e retorno de rastreio.
- [x] **YGO-29:** Interface web `#modal-bridge` (`static/js/bridge.js`, badge global, inbox acionável, fila multi-coleção) e userscripts `myp_assistido.user.js` v2.1.0 + `yugipedia_export.user.js` v2.0.0.