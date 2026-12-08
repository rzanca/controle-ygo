# HANDOFF — Controle YGO + MYP

- **Data:** 2026-12-07
- **Estado:** V1.5 operacional em produção local (`http://127.0.0.1:8000`) com banco real `estoque_ygo.db`.
- **Userscripts ativos:** `userscripts/myp_assistido.user.js` (v1.6) e `userscripts/yugipedia_export.user.js` (v1.1).

## O que já está pronto e validado
- Importação MYP (Catálogo, Opções, Estoque com match em 4 níveis e Log de Confirmação).
- Reconciliação Yugipedia com suporte a sufixos (`P1` / `Extended Art`) e mapeamento de raridades novas.
- Estoque por coleção com dropdowns (`idioma`, `qualidade`, `raridade`, `status`), precificação em lote e observação por carta.
- Vendas com sub-abas (Nova Venda, Histórico com filtros + export CSV + WhatsApp, Clientes), desconto, forma e status de pagamento (`PAGO` / `PENDENTE`).
- Financeiro (Compras de selados, Despesas operacionais, Dashboard CNPJ/ROI).
- **REF-01 concluída:** `app.py` fatiado em `schemas.py`, `services/` (`myp_diff.py`, `yugipedia_match.py`, `precificacao.py`) e `routers/` (`colecoes.py`, `importacao.py`, `estoque.py`, `clientes.py`, `vendas.py`, `financeiro.py`).
- **REF-02 concluída:** CSS extraído para `static/styles.css` e `static/app.js` fatiado em ES Modules nativos em `static/js/` (`state.js`, `api.js`, `dashboard.js`, `estoque.js`, `importar.js`, `clientes.js`, `vendas.js`, `financeiro.js`, `main.js`).

- **REF-03 concluída:** suíte ampliada com `tests/test_reconciliacao.py` e `tests/test_vendas_caixa.py` (10 testes passando).

## Estado da Fase 2
- Fase 2 (Refatoração Modular e Cobertura de Testes) encerrada; pronto para iniciar Fase 3 (V2).

## Próxima tarefa imediata
- **YGO-01** (ou próxima prioridade da Fase 3 em `docs/BACKLOG.md`).
