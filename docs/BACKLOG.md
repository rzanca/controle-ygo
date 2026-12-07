# BACKLOG — Controle YGO + MYP

## Fase 2 — Refatoração Modular (prioridade imediata)
- [x] **REF-01:** Extrair `schemas.py`, `services/` (`myp_diff.py`, `yugipedia_match.py`, `precificacao.py`) e `routers/` (`colecoes.py`, `importacao.py`, `estoque.py`, `vendas.py`, `clientes.py`, `financeiro.py`) mantendo todas as rotas `/api/*` e passando `verify_ygo.ps1`.
- [x] **REF-02:** Extrair `static/styles.css` do `index.html` e dividir `static/app.js` em `static/js/*.js` (ES Modules) sem quebrar handlers da interface.
- [ ] **REF-03:** Ampliar suíte de testes (`test_reconciliacao.py` e `test_vendas_caixa.py`) cobrindo exportação CSV de vendas, filtros de histórico e edge cases de `ZERAR`.

## Fase 3 — Evolução V2 (pós-refatoração)
- [ ] **YGO-01:** Controle de trocas / entrada de avulsas como parte do pagamento de uma venda presencial.
- [ ] **YGO-02:** Relatório mensal consolidado para MEI/CNPJ (faturamento bruto por canal, despesas, lucro líquido e exportação pronta para contabilidade).
- [ ] **YGO-03:** Modo consulta rápida via celular na rede local (LAN) para conferir estoque, preço e pasta em encontros presenciais.
- [ ] **YGO-04:** Backup automático diário rotativo (manter últimos 14 snapshots em `backups/`).
