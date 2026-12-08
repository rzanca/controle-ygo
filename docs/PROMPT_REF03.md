# Prompt Cirúrgico — REF-03 (Colar no Antigravity)

Siga estritamente `GEMINI.md`. Leia apenas `docs/HANDOFF.md`, `docs/SYMBOLS.md`, `docs/CONTRATOS_CSV.md`, `tests/conftest.py` e `tests/test_core.py`. Abra arquivos de `routers/` ou `services/` somente se precisar conferir um detalhe de validação ou corrigir um bug real revelado por teste.

## Objetivo (REF-03)
Ampliar a rede de segurança do backend criando `tests/test_reconciliacao.py` e `tests/test_vendas_caixa.py` (sem duplicar os cenários já cobertos em `tests/test_core.py`), cobrindo os edge cases críticos da operação MYP, estoque, vendas e financeiro antes da V2.

## Cenários obrigatórios

### 1. `tests/test_reconciliacao.py`
- **Exportação MYP (`GET /api/colecoes/{id}/exportar-myp`) e `ZERAR`:**
  - Item com `quantidade > 0` e `preco_venda_centavos` definido sai com `acao=ATUALIZAR`, `item_id_local` e preço com vírgula (`12,50`).
  - Item com `quantidade > 0` mas **sem preço** NÃO sai na exportação; quando nenhum item estiver elegível, a rota retorna `400`.
  - Item já cadastrado no MYP (`ja_no_myp = 1`) cuja quantidade foi zerada (`quantidade = 0`, `sincronizado_myp = 0`) sai no modo `pendentes` com `acao=ZERAR`, `quantidade=0` e `preco=""` (vazio).
  - Item com `quantidade = 0` e `ja_no_myp = 0` NÃO sai como `ZERAR`.
  - Log de confirmação com `acao=ZERAR` e `sync_resultado=OK` limpa `idestoque_myp`, marca `ja_no_myp = 0` e `sincronizado_myp = 1`; `GET /api/sync-logs` retorna o registro com os contadores corretos.
- **Aplicação da conciliação de estoque (`POST /api/importar/estoque/aplicar`):**
  - Cobrir as 4 ações: `criar`, `atualizar_local`, `vincular_id` e `zerar_local` (validando `ja_no_myp`, `sincronizado_myp`, `idestoque_myp`, quantidade e preço resultantes).
- **Trava de variante base (`DELETE /api/estoque/{id}`):**
  - Tentativa de deletar a única linha base de uma carta retorna `400`.
  - Com 2 variantes na mesma carta, deletar a variante extra retorna `200` e mantém a linha base.
- **CSV inválido (`POST /api/importar/csv`):**
  - Cabeçalho não reconhecido retorna `400`.

### 2. `tests/test_vendas_caixa.py`
- **Filtros e pesquisa de histórico (`GET /api/vendas`):**
  - Filtrar por `canal` (`MYP` vs `PRESENCIAL`), `status_pagamento` (`PAGO` vs `PENDENTE`), `cliente_id`, intervalo `data_ini` / `data_fim` e busca textual `q` (por nome/código de carta e por observação), validando `resumo` (`qtd_vendas`, `qtd_cartas`, `bruto_total`, `liquido_total`, `pendente_total`).
- **Exportação CSV de vendas (`GET /api/vendas/exportar-csv`):**
  - Respeita os filtros da query string, retorna UTF-8 com BOM (`\ufeff`), separador `;` e todas as colunas esperadas (`id_venda` até `itens`).
- **Regras de negócio de venda (`POST` / `PATCH` / `DELETE /api/vendas`):**
  - Estoque insuficiente retorna `400` sem abater estoque.
  - Venda `MYP` com taxa, frete recebido, frete pago e embalagem calcula `liquido_centavos` exato em centavos inteiros.
  - Venda com nome avulso + `salvar_cliente_novo=True` cria o cliente automaticamente e vincula `cliente_id`.
  - `PATCH /api/vendas/{id}` altera `status_pagamento` (`PENDENTE` -> `PAGO`) e `observacao`, zerando o `a_receber` no Dashboard.
- **Clientes (`PATCH` / `DELETE /api/clientes/{id}`):**
  - Renomear cliente propaga `vendas.comprador`; excluir cliente mantém a venda no histórico.
- **Financeiro, ROI e Backup (`routers/financeiro.py` e `app.py`):**
  - CRUD de `/api/compras` (vinculada à coleção) e `/api/despesas`, conferindo `fluxo_caixa` e `roi_colecoes` (`investido`, `vendido_bruto`, `unidades_restantes`) no `GET /api/dashboard`.
  - `GET /` retorna `200` (HTML) e `GET /api/backup` retorna `200` com conteúdo binário do SQLite temporário.

## Restrições obrigatórias
1. NÃO alterar código de produção (`app.py`, `routers/`, `services/`, `database.py`, `static/`), **exceto** se algum teste expor um bug real — nesse caso, corrija o bug de forma mínima e destaque na resposta.
2. Todos os testes devem usar exclusivamente a fixture `client` (`tmp_path` isolado), nunca tocando em `estoque_ygo.db`.
3. Execute `powershell -ExecutionPolicy Bypass -File .\scripts\verify_ygo.ps1` e garanta saída `0` com toda a suíte passando.
4. Atualize `docs/HANDOFF.md` (encerrando a Fase 2) e marque `REF-03` como `[x]` em `docs/BACKLOG.md`.