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
- [ ] **YGO-14:** Filtros facetados retráteis, chips removíveis e 6 Visões Salvas (+ presets customizados em `localStorage`).
- [ ] **YGO-15:** Edição em Lote contextual (barra flutuante + `Shift+Clique` + Dry-Run + Undo 1 passo em SQLite).
- [ ] **YGO-16:** Auto-Classificador determinístico de pastas (regras editáveis com raridades reais MYP e `{SET}`).
- [ ] **YGO-17:** Dashboard acionável (Fila de Ação, Concentração de Capital, Aging via `entrada_estoque_em` e 2 gráficos SVG opcionais em `<details>`).
- [ ] **YGO-18:** *(Opcional)* Paleta de comandos `Ctrl+K` em `<dialog>` nativo.