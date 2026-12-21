# Relatório de Execução — Fase 6: Ponte Direta (Violentmonkey Firefox ↔ FastAPI)

- **Branch:** `feat/fase6-ponte-direta`
- **Data:** 2026-12-21
- **Status:** Concluída (`verify_ygo.py` exit code `0`, **87 testes passando**)

## Progresso por Etapa
- [x] **Etapa 0 — Alinhamento de Base (`v2.0.2`):** Cabeçalho de `docs/HANDOFF.md` atualizado para `2026-12-21` / `myp_assistido.user.js (v2.0.2)` e rótulo visual em `criarPainelPedido()` alinhado para `v2.0.2`.
- [x] **Etapa 1 — `YGO-26`:** Fundação de segurança, CORS restrito, backup pré-mutação (`pre_bridge_estoque_ygo_*`), `bridge_inbox` e `bridge_jobs` implementados em `database.py`, `services/backup.py`, `services/bridge.py`, `routers/bridge.py`, `schemas.py`, `app.py` e testados em `tests/test_bridge.py`.
- [x] **Etapa 2 — `YGO-27`:** Helpers compartilhados extraídos (`services/myp_upload.py`, `aplicar_resultado_sync_item` em `routers/importacao.py`) e endpoints MYP da ponte (`sincronizar-colecao`, `pendentes`, `confirmar-item`, `finalizar-sync`, `fila-cotacao`, `livro-ofertas`) em `services/bridge_myp.py` + `routers/bridge.py`.
- [x] **Etapa 3 — `YGO-28`:** Ponte direta Yugipedia (`POST /api/bridge/yugipedia`, `vincular-colecao`), pedidos MYP (`POST /api/bridge/myp/pedido`), conferência de status (`POST /api/bridge/myp/pedidos-status`) e retorno de rastreio (`GET /api/bridge/myp/pedido/{pedido_id}/rastreio`) implementados em `services/bridge_pedidos.py` e `routers/bridge.py`.
- [x] **Etapa 4 — `YGO-29A`:** Interface web da Ponte Direta (`#modal-bridge`, `static/js/bridge.js`, badge `#nav-badge-bridge` via `/api/resumo-badges`), inbox acionável (Pedido → PDV, Yugipedia → Reconciliação, Diff → Conciliação) e fila multi-coleção implementados preservando invariante 100% offline.
- [x] **Etapa 5 — `YGO-29B`:** `userscripts/myp_assistido.user.js` atualizado para `v2.1.0` e `userscripts/yugipedia_export.user.js` para `v2.0.0` com `GM_xmlhttpRequest`, mini-painel `⚙ Ponte`, sync direto, upload linha-a-linha com pausar/parar e log opcional, cotação de livro com proteção Cloudflare/429, fila multi-coleção com executar/pausar/abortar, envio de pedido, conferência de status e preenchimento assistido de rastreio (sem submit automático).
- [x] **Etapa 6 — Fechamento:** Testes estáticos dos userscripts e invariante offline adicionados em `tests/test_bridge.py`; `docs/CONTRATOS_CSV.md` (Seção 10), `docs/BACKLOG.md` (Fase 6), `docs/HANDOFF.md` e este relatório atualizados.

## Commits da Fase 6 (`feat/fase6-ponte-direta`)
- `5a202e9` — `chore: alinhar cabecalhos HANDOFF e painel de pedido para base v2.0.2`
- `1d7a152` — `feat(YGO-26): fundacao da ponte direta com token, CORS restrito, backup pre-mutacao, inbox e jobs`
- `8ca9fc4` — `feat(YGO-27): endpoints bridge para colecoes, pendentes linha-a-linha e livro de ofertas MYP`
- `7d463a0` — `feat(YGO-28): ponte direta Yugipedia, pedidos MYP, conferencia de status e retorno de rastreio`
- `041e002` — `feat(YGO-29A): interface da Ponte Direta, inbox acionavel e fila multi-colecao`
- `a398ca1` — `feat(YGO-29B): userscripts MYP v2.1.0 e Yugipedia v2.0.0 com ponte direta Violentmonkey`
- `10309b0` — `docs(fase6): contratos da ponte direta, testes finais e relatorio da fase 6`
- `7c95076` — `feat(YGO-25): consolidar arquivos de precificacao v2, livro de ofertas e Melhor Envio no PDV`

## Invariantes Verificadas
- **Offline:** `/`, `/static/styles.css`, `/static/js/estoque_grid.js` e `/static/js/bridge.js` retornam HTTP 200 sem `http://` ou `https://`.
- **Segurança:** `X-YGO-Bridge-Token` validado via `hmac.compare_digest`; CORS restrito a `mypcards.com`, `yugipedia.com` e `127.0.0.1/localhost:8000`.
- **Higiene Git:** Nenhum arquivo em `exports/`, `.db` ou `.csv` operacional foi modificado ou commitado; branch `main` intacta.
- **Retrocompatibilidade:** Todos os endpoints `/api/*` e fluxos CSV/Clipboard anteriores seguem disponíveis como fallback.

## Checklist de Configuração Pós-Execução (Usuário)
1. Atualizar no **Violentmonkey (Firefox)** os dois userscripts:
   - `userscripts/myp_assistido.user.js` (`v2.1.0`)
   - `userscripts/yugipedia_export.user.js` (`v2.0.0`)
2. Reiniciar o servidor local (`http://127.0.0.1:8000`) para aplicar as migrações aditivas (`colecoes.myp_*`, `bridge_inbox`, `bridge_jobs`).
3. No app Controle YGO, clicar no botão **`Ponte`** no cabeçalho superior.
4. Clicar em **`Mostrar / Copiar Token`**.
5. No Firefox, abrir uma página do MYP Cards e outra do Yugipedia, clicar no ícone **`⚙`** no canto do painel flutuante, colar o token no campo correspondente e clicar em **`Salvar e Testar`** até aparecer `● Conectado`.
