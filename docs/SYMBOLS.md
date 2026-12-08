# SYMBOLS — Controle YGO + MYP
_Gerado automaticamente em 2026-12-08 11:01 por `scripts/build_context.py`._

## Schema SQLite (tabelas reais)
- **`catalogo_cartas`**: id:INTEGER, colecao_id:INTEGER, idproduto:TEXT, codigo:TEXT, nome:TEXT, qtd_mercado:INTEGER, min_preco_centavos:INTEGER, med_preco_centavos:INTEGER, raridades_possiveis_json:TEXT, atualizado_em:TEXT
- **`clientes`**: id:INTEGER, nome:TEXT, apelido_myp:TEXT, whatsapp:TEXT, cidade:TEXT, observacao:TEXT, criado_em:TEXT
- **`colecoes`**: id:INTEGER, nome_slug:TEXT, nome_exibicao:TEXT, opcoes_json:TEXT, ultima_cotacao_em:TEXT
- **`compras_lotes`**: id:INTEGER, data:TEXT, tipo:TEXT, descricao:TEXT, colecao_id:INTEGER, valor_total_centavos:INTEGER, observacao:TEXT
- **`despesas_operacionais`**: id:INTEGER, data:TEXT, categoria:TEXT, descricao:TEXT, valor_centavos:INTEGER
- **`estoque_itens`**: id:INTEGER, catalogo_id:INTEGER, idestoque_myp:TEXT, idioma:TEXT, qualidade:TEXT, raridade:TEXT, status:TEXT, quantidade:INTEGER, preco_venda_centavos:INTEGER, observacao:TEXT, precificado_auto:INTEGER, ja_no_myp:INTEGER, sincronizado_myp:INTEGER, atualizado_em:TEXT
- **`sync_logs`**: id:INTEGER, data_hora:TEXT, colecao_id:INTEGER, colecao_slug:TEXT, total_ok:INTEGER, total_falhas:INTEGER, total_pendentes:INTEGER, detalhes_json:TEXT
- **`venda_itens`**: id:INTEGER, venda_id:INTEGER, estoque_item_id:INTEGER, codigo_snapshot:TEXT, nome_snapshot:TEXT, variante_snapshot:TEXT, quantidade:INTEGER, preco_unitario_centavos:INTEGER
- **`vendas`**: id:INTEGER, data:TEXT, canal:TEXT, comprador:TEXT, subtotal_cartas_centavos:INTEGER, taxa_myp_centavos:INTEGER, frete_recebido_centavos:INTEGER, frete_custo_real_centavos:INTEGER, custo_embalagem_centavos:INTEGER, liquido_centavos:INTEGER, observacao:TEXT, cliente_id:INTEGER, desconto_centavos:INTEGER, forma_pagamento:TEXT, status_pagamento:TEXT

## Rotas FastAPI
### `app.py` (66 linhas)
- `GET /` -> `index()` (L36)
- `GET /api/backup` -> `baixar_backup()` (L41)
- `GET /api/backups` -> `listar_backups()` (L53)
- `POST /api/backups/agora` -> `criar_backup_agora()` (L58)
### `routers/clientes.py` (81 linhas)
- `GET /api/clientes` -> `listar_clientes()` (L11)
- `POST /api/clientes` -> `criar_cliente()` (L39)
- `PATCH /api/clientes/{cliente_id}` -> `atualizar_cliente()` (L56)
- `DELETE /api/clientes/{cliente_id}` -> `excluir_cliente()` (L78)
### `routers/colecoes.py` (179 linhas)
- `GET /api/colecoes` -> `listar_colecoes()` (L16)
- `GET /api/colecoes/{colecao_id}/itens` -> `listar_itens_colecao()` (L41)
- `GET /api/colecoes/{colecao_id}/exportar-myp` -> `exportar_myp()` (L87)
- `POST /api/colecoes/{colecao_id}/marcar-sincronizado` -> `marcar_sincronizado()` (L143)
- `GET /api/sync-logs` -> `listar_sync_logs()` (L163)
### `routers/estoque.py` (227 linhas)
- `POST /api/estoque` -> `criar_variante()` (L16)
- `PATCH /api/estoque/{item_id}` -> `atualizar_estoque()` (L34)
- `DELETE /api/estoque/{item_id}` -> `deletar_variante()` (L88)
- `POST /api/colecoes/{colecao_id}/precificar-lote` -> `precificar_lote()` (L101)
- `GET /api/estoque/pastas` -> `listar_pastas()` (L107)
- `GET /api/estoque/busca` -> `buscar_estoque_disponivel()` (L121)
- `GET /api/estoque/global` -> `listar_estoque_global()` (L143)
- `GET /api/estoque/radar-precos` -> `obter_radar_precos()` (L208)
- `POST /api/estoque/reprecificar-selecionados` -> `reprecificar_selecionados()` (L218)
### `routers/financeiro.py` (217 linhas)
- `GET /api/compras` -> `listar_compras()` (L14)
- `POST /api/compras` -> `criar_compra()` (L41)
- `DELETE /api/compras/{compra_id}` -> `excluir_compra()` (L51)
- `GET /api/despesas` -> `listar_despesas()` (L58)
- `POST /api/despesas` -> `criar_despesa()` (L72)
- `DELETE /api/despesas/{despesa_id}` -> `excluir_despesa()` (L82)
- `GET /api/dashboard` -> `dashboard()` (L89)
- `GET /api/financeiro/relatorio-mensal` -> `obter_relatorio_mensal()` (L174)
- `GET /api/financeiro/relatorio-mensal/csv` -> `exportar_relatorio_mensal_csv()` (L183)
- `GET /api/resumo-badges` -> `resumo_badges()` (L200)
### `routers/importacao.py` (412 linhas)
- `POST /api/importar/csv` -> `importar_csv()` (L160)
- `POST /api/importar/yugipedia/aplicar` -> `aplicar_yugipedia()` (L306)
- `POST /api/importar/estoque/aplicar` -> `aplicar_conciliacao()` (L339)
### `routers/vendas.py` (324 linhas)
- `GET /api/vendas` -> `listar_vendas()` (L105)
- `GET /api/vendas/exportar-csv` -> `exportar_vendas_csv()` (L119)
- `POST /api/vendas/importar-pedido-myp` -> `importar_pedido_myp()` (L167)
- `POST /api/vendas` -> `criar_venda()` (L175)
- `PATCH /api/vendas/{venda_id}` -> `atualizar_venda()` (L270)
- `DELETE /api/vendas/{venda_id}` -> `excluir_venda()` (L310)

## Modelos / Classes Python
### `schemas.py`
- `EstoqueUpdate` (BaseModel) L6: idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, limpar_preco, observacao
- `NovaVariante` (BaseModel) L17: catalogo_id, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, observacao
- `PrecificacaoLote` (BaseModel) L28: base, percentual, piso_centavos, arredondamento_centavos, escopo
- `ReprecificacaoSeletiva` (BaseModel) L36: itens_ids, base, percentual, piso_centavos, arredondamento_centavos
- `AplicarConciliacaoItem` (BaseModel) L44: acao, estoque_item_id, idestoque_myp, idproduto, codigo, nome, idioma, qualidade, raridade, status, quantidade, preco_centavos
- `AplicarConciliacaoPayload` (BaseModel) L61: colecao_id, itens
- `AplicarYugipediaItem` (BaseModel) L66: catalogo_id, raridade_padrao, raridades_possiveis, atualizar_linhas_estoque
- `AplicarYugipediaPayload` (BaseModel) L73: colecao_id, itens
- `CompraCreate` (BaseModel) L78: data, tipo, descricao, colecao_id, valor_total_centavos, observacao
- `DespesaCreate` (BaseModel) L87: data, categoria, descricao, valor_centavos
- `ClienteIn` (BaseModel) L94: nome, apelido_myp, whatsapp, cidade, observacao
- `VendaItemIn` (BaseModel) L102: estoque_item_id, quantidade, preco_unitario_centavos
- `VendaCreate` (BaseModel) L108: data, canal, cliente_id, comprador, salvar_cliente_novo, desconto_centavos, forma_pagamento, status_pagamento, taxa_myp_centavos, frete_recebido_centavos, frete_custo_real_centavos, custo_embalagem_centavos
- `VendaUpdate` (BaseModel) L126: status_pagamento, forma_pagamento, observacao, cliente_id, comprador
- `PedidoMypCompradorIn` (BaseModel) L134: nome, apelido_myp, cidade
- `PedidoMypValoresIn` (BaseModel) L140: subtotal_centavos, frete_recebido_centavos, frete_modalidade, taxa_myp_centavos, taxa_pct, liquido_myp_centavos
- `PedidoMypItemIn` (BaseModel) L149: idestoque_myp, idproduto, codigo, nome, idioma, raridade, qualidade, quantidade, preco_unitario_centavos, total_centavos
- `PedidoMypImportIn` (BaseModel) L162: schema_id, pedido_id, data, status_pagamento, comprador, valores, itens

## Funções Auxiliares Python
### `app.py` (66 linhas)
- `lifespan(_app)` (L15), `global_exception_handler(request, exc)` (L31)
### `database.py` (308 linhas)
- `get_conn()` (L10), `init_db()` (L17), `parse_centavos(valor)` (L168), `parse_int(valor, default)` (L190), `format_csv_preco(centavos)` (L202), `extrair_slug_colecao(filename)` (L208), `normalizar_texto(texto)` (L216), `normalizar_codigo_carta(codigo)` (L221), `extrair_tags_variante(nome)` (L243), `mapear_raridade_myp_detalhado(raridade_yugipedia, opcoes_myp)` (L290)
### `routers/importacao.py` (412 linhas)
- `_ler_csv_upload(raw_bytes)` (L16), `_garantir_colecao(conn, slug, nome_exibicao)` (L31), `_processar_sync_log(registros, col_id_forcado, slug)` (L43)
### `routers/vendas.py` (324 linhas)
- `consultar_vendas_filtradas(conn, q, canal, status_pagamento, cliente_id, data_ini, data_fim)` (L16)
### `services/__init__.py` (6 linhas)
- `agora_iso()` (L4)
### `services/backup.py` (119 linhas)
- `obter_dir_backups(db_path)` (L11), `executar_backup_sqlite(destino, origem)` (L16), `_rotacionar_backups_automaticos(backups_dir, manter)` (L39), `garantir_backup_diario(manter, db_path)` (L54), `criar_backup_manual(db_path)` (L78), `listar_backups(db_path)` (L94)
### `services/myp_diff.py` (170 linhas)
- `_mesma_variante(loc, csv_it)` (L4), `gerar_diff_estoque_myp(conn, col_id, col_slug, registros)` (L13)
### `services/pedido_myp.py` (198 linhas)
- `_norm(val)` (L5), `_mesma_variante(row, item)` (L9), `_buscar_candidatos_disponiveis(conn)` (L19), `_resolver_item(candidatos, alocados, item)` (L37), `resolver_pedido_myp(conn, payload)` (L144)
### `services/precificacao.py` (59 linhas)
- `calcular_preco_centavos(ref_centavos, percentual, piso_centavos, arredondamento_centavos)` (L7), `aplicar_precificacao_lote(conn, colecao_id, body)` (L24)
### `services/radar_precos.py` (154 linhas)
- `analisar_defasagem_precos(conn, limite_abaixo_pct, limite_acima_pct, colecao_id)` (L7), `aplicar_reprecificacao_seletiva(conn, itens_ids, base, percentual, piso_centavos, arredondamento_centavos)` (L109)
### `services/relatorio_mensal.py` (216 linhas)
- `validar_ou_resolver_mes(mes)` (L9), `_fmt_csv_valor(centavos)` (L18), `gerar_relatorio_mensal(conn, mes)` (L23), `gerar_csv_relatorio_mensal(rel)` (L146)
### `services/yugipedia_match.py` (174 linhas)
- `analisar_yugipedia_preview(conn, col_id, col_slug, opcoes_json, registros)` (L7)

## JavaScript & Userscripts
### `static/js/api.js` (93 linhas)
- `esc(s)` (L1), `codigoCurto(cod)` (L9), `fmtBRL(c)` (L13), `fmtNumInput(c)` (L18), `parseBRL(str)` (L23), `toast(msg, erro = false)` (L32), `api(url, opts = {})` (L42), `comBotaoCarregando(btn, fn)` (L56), `atualizarBadgesGlobais()` (L67), `carregarPastas()` (L83), `preencherDatalist(id, arr)` (L90)
### `static/js/clientes.js` (118 linhas)
- `carregarClientes()` (L4), `atualizarSelectsClientes()` (L11), `renderizarTabelaClientes()` (L31), `verVendasDoCliente(clienteId)` (L54), `abrirModalCliente(clienteId, selecionarNaVenda = false)` (L59), `fecharModalCliente()` (L73), `salvarClienteModal()` (L77), `excluirCliente(id)` (L113)
### `static/js/dashboard.js` (135 linhas)
- `carregarDashboard(abrirTabFn)` (L3), `irParaSemPreco()` (L44), `obterMesSelecionado()` (L50), `abrirRelatorioMensal()` (L54), `fecharRelatorioMensal()` (L128), `exportarRelatorioMensalCSV()` (L132)
### `static/js/estoque.js` (419 linhas)
- `abrirSubTabEstoque(nome, btn)` (L5), `carregarColecoes()` (L15), `carregarItensColecao()` (L51), `atualizarBadgesColecao()` (L85), `filtrarSemPrecoColecao()` (L106), `montarSelectCampo(itemId, campo, chaveOpcoes, valorAtual, larguraPx)` (L112), `montarSelectRaridade(item)` (L122), `ordenarEstoque(col)` (L158), `renderizarTabelaEstoque()` (L168), `alterarQtd(id, delta)` (L254), `salvarCampo(id, payload)` (L262), `aoPressionarTeclaPreco(ev, id, el)` (L277), `salvarPreco(id, valStr)` (L290), `aplicarPrecificacaoLote(btn)` (L295), `exportarMYP(modo)` (L317), `marcarSincronizado()` (L325), `preencherSelectModal(elId, chaveOpcoes, valorSelecionado)` (L334), `abrirModalVar(itemId)` (L343), `confirmarNovaVariante()` (L377), `fecharModalVar()` (L399), `importarLogSyncRapido(inputEl)` (L403)
### `static/js/financeiro.js` (104 linhas)
- `obterQueryMesFin()` (L3), `carregarFinanceiro()` (L8), `limparMesFinanceiro()` (L12), `carregarCompras()` (L18), `salvarCompra(btn)` (L33), `excluirCompra(id)` (L57), `carregarDespesas()` (L63), `salvarDespesa(btn)` (L78), `excluirDespesa(id)` (L100)
### `static/js/importar.js` (392 linhas)
- `inicializarDropzoneImportacao()` (L5), `enviarCSV(btn)` (L38), `abrirPreviewYugipedia(res)` (L96), `renderizarMapaNaoMapeadas()` (L124), `recalcularRaridadesItemYugi(it)` (L158), `definirMapaRaridade(orig, destino)` (L183), `trocarMatchYugipedia(itemIdx, yugiIdxStr)` (L189), `trocarRaridadePadraoYugi(itemIdx, val)` (L220), `alternarAplicarYugi(itemIdx, checked)` (L228), `marcarTodosYugi(marcar)` (L232), `renderizarPreviewYugipedia()` (L240), `aplicarYugipediaConfirmado(btn)` (L304), `marcarDiffs(soDivergentes)` (L332), `aplicarConciliacao(btn)` (L339), `carregarSyncLogs()` (L374)
### `static/js/main.js` (237 linhas)
- `abrirTab(nome, btn)` (L97)
### `static/js/radar_precos.js` (143 linhas)
- `obterItensVisiveisRadar()` (L4), `atualizarContadorSelecao()` (L9), `analisarRadarPrecos(btn = null)` (L18), `renderizarTabelaRadar()` (L38), `alternarSelecaoRadar(id, checked)` (L91), `marcarTodosRadar(marcar)` (L97), `salvarPrecoRadar(id, valStr)` (L106), `aplicarReprecificacaoRadar(btn)` (L119)
### `static/js/state.js` (57 linhas)
- `obterListaOpcoes(chave, valorAtual = '')` (L39)
### `static/js/vendas.js` (589 linhas)
- `abrirSubTabVenda(nome, btn)` (L8), `aoTrocarClienteVenda()` (L17), `alternarCanalVenda()` (L34), `buscarCartasVenda()` (L52), `addCarrinhoIdx(idx)` (L77), `renderCarrinho()` (L101), `atualizarQtdCarrinho(idx, valStr)` (L126), `atualizarPrecoCarrinho(idx, valStr)` (L134), `removerItemCarrinho(idx)` (L142), `ajustarQtdCarrinho(idx, delta)` (L148), `recalcularTaxaPct()` (L156), `atualizarResumoVenda()` (L167), `salvarVenda(btn)` (L184), `obterParamsFiltroVendas()` (L238), `carregarVendasDebounced()` (L255), `limparFiltrosVendas()` (L260), `exportarVendasCSV()` (L268), `carregarVendas()` (L273), `abrirDetalheVenda(vendaId)` (L323), `fecharModalVendaDetalhe()` (L386), `alternarStatusVenda(vendaId, novoStatus, reabrir = false)` (L390), `salvarObsVenda(vendaId)` (L403), `copiarResumoWhatsApp(vendaId)` (L415), `abrirModalImportarPedidoMyp()` (L434), `fecharModalImportarPedidoMyp()` (L455), `lerClipboardPedidoMyp()` (L459), `carregarPedidoMypNaVenda(btn, forcarDuplicado = false)` (L470), `excluirVenda(id, fecharModal = false)` (L581)
### `userscripts/myp_assistido.user.js` v1.7 (841 linhas)
- `sleep(ms)` (L17), `limparTexto(el)` (L18), `obterDataLocal()` (L20), `obterHoraLocal()` (L25), `sanitizarNomeArquivo(texto)` (L30), `obterNomeColecao()` (L38), `escaparCSV(v)` (L52), `baixarArquivoCSV(nomeArquivo, linhasArray)` (L57), `parseNumero(str)` (L66), `formatarPrecoParaCampo(valorStr, referenciaStr)` (L74), `extrairOpcoesSelect(selectEl)` (L82), `obterLinhasCarta()` (L89), `exportarCSV()` (L135), `exportarEstoqueCadastrado()` (L166), `parseCSV(texto)` (L190), `definirSelect(selectEl, valorDesejado)` (L218), `preencherInput(inputEl, valor)` (L234), `aguardarSalvamento(row)` (L242), `linhaEstaOcupada(l)` (L257), `encontrarLinhaCorrespondente(linhasPagina, reg, usadasSet)` (L263), `montarLinhaLog(reg, idEstoqueFinal, resultado, detalhe)` (L307), `gerarCSVLog(colecao, logRegistros)` (L326), `processarArquivoCSV(file)` (L343), `atualizarStatus(msg)` (L518), `criarPainel()` (L520), `normSemAcento(str)` (L570), `parseCentavosMyp(str)` (L574), `mapearIdiomaMyp(title)` (L590), `extrairPedidoVendaMyp()` (L595), `ehPedidoDeVenda(article)` (L753), `abrirModalFallbackJson(jsonStr)` (L762), `criarPainelPedido(article)` (L787), `inicializar()` (L826)
### `userscripts/yugipedia_export.user.js` v1.1 (166 linhas)
- `limparTexto(str)` (L13), `sanitizarNome(str)` (L17), `escaparCSV(v)` (L26), `extrairRaridadesCelula(td)` (L31), `construirGradeTabela(tabela)` (L46), `exportarYugipedia()` (L74), `criarBotao()` (L146)
