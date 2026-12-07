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

## Gargalo atual (motivo da Fase 2)
- `static/app.js` ainda está monolítico; fatiar antes de implementar features da V2 para reduzir consumo de tokens no Antigravity.

## Próxima tarefa imediata
- **REF-02:** Extrair `static/styles.css` do `index.html` e dividir `static/app.js` em `static/js/*.js` (ES Modules).
