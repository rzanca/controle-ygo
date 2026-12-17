# SYMBOLS — Controle YGO + MYP
_Gerado automaticamente em 2026-12-16 22:46 por `scripts/build_context.py`._

## Schema SQLite (tabelas reais)
- **`app_config`**: chave:TEXT, valor_json:TEXT, atualizado_em:TEXT
- **`catalogo_cartas`**: id:INTEGER, colecao_id:INTEGER, idproduto:TEXT, codigo:TEXT, nome:TEXT, qtd_mercado:INTEGER, min_preco_centavos:INTEGER, med_preco_centavos:INTEGER, raridades_possiveis_json:TEXT, atualizado_em:TEXT
- **`clientes`**: id:INTEGER, nome:TEXT, apelido_myp:TEXT, whatsapp:TEXT, cidade:TEXT, observacao:TEXT, criado_em:TEXT
- **`colecoes`**: id:INTEGER, nome_slug:TEXT, nome_exibicao:TEXT, opcoes_json:TEXT, ultima_cotacao_em:TEXT
- **`compras_lotes`**: id:INTEGER, data:TEXT, tipo:TEXT, descricao:TEXT, colecao_id:INTEGER, valor_total_centavos:INTEGER, observacao:TEXT
- **`despesas_operacionais`**: id:INTEGER, data:TEXT, categoria:TEXT, descricao:TEXT, valor_centavos:INTEGER
- **`estoque_itens`**: id:INTEGER, catalogo_id:INTEGER, idestoque_myp:TEXT, idioma:TEXT, qualidade:TEXT, raridade:TEXT, status:TEXT, quantidade:INTEGER, preco_venda_centavos:INTEGER, observacao:TEXT, precificado_auto:INTEGER, ja_no_myp:INTEGER, sincronizado_myp:INTEGER, atualizado_em:TEXT, entrada_estoque_em:TEXT
- **`lote_undo_snapshot`**: id:INTEGER, token:TEXT, criado_em:TEXT, descricao:TEXT, payload_json:TEXT
- **`reserva_itens`**: id:INTEGER, reserva_id:INTEGER, estoque_item_id:INTEGER, codigo_snapshot:TEXT, nome_snapshot:TEXT, variante_snapshot:TEXT, quantidade:INTEGER, preco_unitario_centavos:INTEGER
- **`reservas`**: id:INTEGER, criado_em:TEXT, valido_ate:TEXT, cliente_id:INTEGER, comprador:TEXT, status:TEXT, observacao:TEXT, venda_id:INTEGER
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
### `routers/colecoes.py` (186 linhas)
- `GET /api/colecoes` -> `listar_colecoes()` (L16)
- `GET /api/colecoes/{colecao_id}/itens` -> `listar_itens_colecao()` (L41)
- `GET /api/colecoes/{colecao_id}/exportar-myp` -> `exportar_myp()` (L94)
- `POST /api/colecoes/{colecao_id}/marcar-sincronizado` -> `marcar_sincronizado()` (L150)
- `GET /api/sync-logs` -> `listar_sync_logs()` (L170)
### `routers/estoque.py` (257 linhas)
- `POST /api/estoque` -> `criar_variante()` (L17)
- `PATCH /api/estoque/{item_id}` -> `atualizar_estoque()` (L37)
- `DELETE /api/estoque/{item_id}` -> `deletar_variante()` (L94)
- `POST /api/colecoes/{colecao_id}/precificar-lote` -> `precificar_lote()` (L107)
- `GET /api/estoque/pastas` -> `listar_pastas()` (L113)
- `GET /api/estoque/busca` -> `buscar_estoque_disponivel()` (L127)
- `GET /api/estoque/global` -> `listar_estoque_global()` (L160)
- `GET /api/estoque/radar-precos` -> `obter_radar_precos()` (L232)
- `POST /api/estoque/reprecificar-selecionados` -> `reprecificar_selecionados()` (L242)
- `POST /api/estoque/casar-lista` -> `casar_lista()` (L255)
### `routers/estoque_lote.py` (97 linhas)
- `POST /api/estoque/lote/preview` -> `preview_lote()` (L32)
- `POST /api/estoque/lote/aplicar` -> `aplicar_lote()` (L38)
- `GET /api/estoque/lote/ultimo-undo` -> `ultimo_undo()` (L44)
- `POST /api/estoque/lote/desfazer` -> `desfazer_lote()` (L51)
- `GET /api/estoque/classificador/regras` -> `obter_regras_classificador()` (L65)
- `PUT /api/estoque/classificador/regras` -> `atualizar_regras_classificador()` (L74)
- `POST /api/estoque/classificador/simular` -> `simular_classificador()` (L84)
- `POST /api/estoque/classificador/aplicar` -> `aplicar_classificador()` (L95)
### `routers/financeiro.py` (241 linhas)
- `GET /api/compras` -> `listar_compras()` (L17)
- `POST /api/compras` -> `criar_compra()` (L43)
- `DELETE /api/compras/{compra_id}` -> `excluir_compra()` (L53)
- `GET /api/despesas` -> `listar_despesas()` (L60)
- `POST /api/despesas` -> `criar_despesa()` (L74)
- `DELETE /api/despesas/{despesa_id}` -> `excluir_despesa()` (L84)
- `GET /api/dashboard` -> `dashboard()` (L91)
- `GET /api/dashboard/insights` -> `dashboard_insights()` (L176)
- `GET /api/financeiro/relatorio-mensal` -> `obter_relatorio_mensal()` (L185)
- `GET /api/financeiro/relatorio-mensal/csv` -> `exportar_relatorio_mensal_csv()` (L194)
- `GET /api/resumo-badges` -> `resumo_badges()` (L211)
### `routers/importacao.py` (517 linhas)
- `POST /api/importar/csv` -> `importar_csv()` (L319)
- `POST /api/importar/lote` -> `importar_lote()` (L338)
- `POST /api/importar/yugipedia/aplicar` -> `aplicar_yugipedia()` (L408)
- `POST /api/importar/estoque/aplicar` -> `aplicar_conciliacao()` (L441)
### `routers/reservas.py` (196 linhas)
- `GET /api/reservas` -> `listar_reservas()` (L17)
- `POST /api/reservas` -> `criar_reserva()` (L77)
- `PATCH /api/reservas/{reserva_id}` -> `atualizar_reserva()` (L151)
- `DELETE /api/reservas/{reserva_id}` -> `excluir_reserva()` (L181)
- `GET /api/reservas/{reserva_id}/picking` -> `obter_picking_reserva()` (L191)
### `routers/vendas.py` (340 linhas)
- `GET /api/vendas` -> `listar_vendas()` (L106)
- `GET /api/vendas/exportar-csv` -> `exportar_vendas_csv()` (L120)
- `POST /api/vendas/importar-pedido-myp` -> `importar_pedido_myp()` (L168)
- `GET /api/vendas/{venda_id}/picking` -> `obter_picking_venda()` (L176)
- `POST /api/vendas` -> `criar_venda()` (L185)
- `PATCH /api/vendas/{venda_id}` -> `atualizar_venda()` (L286)
- `DELETE /api/vendas/{venda_id}` -> `excluir_venda()` (L326)

## Modelos / Classes Python
### `schemas.py`
- `EstoqueUpdate` (BaseModel) L7: idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, limpar_preco, observacao
- `NovaVariante` (BaseModel) L18: catalogo_id, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, observacao
- `PrecificacaoLote` (BaseModel) L29: base, percentual, piso_centavos, arredondamento_centavos, escopo
- `ReprecificacaoSeletiva` (BaseModel) L37: itens_ids, base, percentual, piso_centavos, arredondamento_centavos
- `AplicarConciliacaoItem` (BaseModel) L45: acao, estoque_item_id, idestoque_myp, idproduto, codigo, nome, idioma, qualidade, raridade, status, quantidade, preco_centavos
- `AplicarConciliacaoPayload` (BaseModel) L62: colecao_id, itens
- `AplicarYugipediaItem` (BaseModel) L67: catalogo_id, raridade_padrao, raridades_possiveis, atualizar_linhas_estoque
- `AplicarYugipediaPayload` (BaseModel) L74: colecao_id, itens
- `CompraCreate` (BaseModel) L79: data, tipo, descricao, colecao_id, valor_total_centavos, observacao
- `DespesaCreate` (BaseModel) L88: data, categoria, descricao, valor_centavos
- `ClienteIn` (BaseModel) L95: nome, apelido_myp, whatsapp, cidade, observacao
- `VendaItemIn` (BaseModel) L103: estoque_item_id, quantidade, preco_unitario_centavos
- `VendaCreate` (BaseModel) L109: data, canal, cliente_id, comprador, salvar_cliente_novo, desconto_centavos, forma_pagamento, status_pagamento, taxa_myp_centavos, frete_recebido_centavos, frete_custo_real_centavos, custo_embalagem_centavos
- `VendaUpdate` (BaseModel) L128: status_pagamento, forma_pagamento, observacao, cliente_id, comprador
- `PedidoMypCompradorIn` (BaseModel) L136: nome, apelido_myp, cidade
- `PedidoMypValoresIn` (BaseModel) L142: subtotal_centavos, frete_recebido_centavos, frete_modalidade, taxa_myp_centavos, taxa_pct, liquido_myp_centavos
- `PedidoMypItemIn` (BaseModel) L151: idestoque_myp, idproduto, codigo, nome, idioma, raridade, qualidade, quantidade, preco_unitario_centavos, total_centavos
- `PedidoMypImportIn` (BaseModel) L164: schema_id, pedido_id, data, status_pagamento, comprador, valores, itens
- `CasarListaIn` (BaseModel) L176: texto, apenas_com_preco
- `ReservaItemIn` (BaseModel) L181: estoque_item_id, quantidade, preco_unitario_centavos
- `ReservaCreate` (BaseModel) L187: valido_ate, cliente_id, comprador, observacao, itens
- `ReservaUpdate` (BaseModel) L195: status, valido_ate, observacao
- `ReprecificacaoLoteAcaoIn` (BaseModel) L201: modo, percentual, valor_centavos, piso_centavos, arredondamento_centavos
- `LoteEstoqueIn` (BaseModel) L216: itens_ids, observacao, modo_observacao, idioma, qualidade, raridade, status, quantidade_modo, quantidade_valor, reprecificar, entrada_estoque_em
- `LoteUndoIn` (BaseModel) L246: token, ignorar_conflitos
- `RegraPastaIn` (BaseModel) L257: id, nome, ativa, destino, raridades_termos, preco_min_centavos, preco_max_centavos
- `RegrasPastasPayload` (BaseModel) L272: regras
- `ClassificadorSimularIn` (BaseModel) L276: colecao_id, apenas_sem_pasta, apenas_em_estoque
- `ClassificadorAplicarItemIn` (BaseModel) L282: estoque_item_id, pasta
- `ClassificadorAplicarIn` (BaseModel) L287: itens
### `services/lote_estoque.py`
- `SnapshotNaoEncontradoError` (Exception) L21: 
- `ConflitoUndoError` (Exception) L25: 

## Funções Auxiliares Python
### `app.py` (66 linhas)
- `lifespan(_app)` (L15), `global_exception_handler(request, exc)` (L31)
### `database.py` (361 linhas)
- `get_conn()` (L10), `init_db()` (L18), `parse_centavos(valor)` (L221), `parse_int(valor, default)` (L243), `format_csv_preco(centavos)` (L255), `extrair_slug_colecao(filename)` (L261), `normalizar_texto(texto)` (L269), `normalizar_codigo_carta(codigo)` (L274), `extrair_tags_variante(nome)` (L296), `mapear_raridade_myp_detalhado(raridade_yugipedia, opcoes_myp)` (L343)
### `routers/importacao.py` (517 linhas)
- `_ler_csv_upload(raw_bytes)` (L16), `_garantir_colecao(conn, slug, nome_exibicao)` (L31), `_processar_sync_log(registros, col_id_forcado, slug)` (L43), `_classificar_csv(headers)` (L168), `_processar_csv_unico(tipo, registros, filename, col_id_forcado, colecao_slug_manual)` (L183)
### `routers/vendas.py` (340 linhas)
- `consultar_vendas_filtradas(conn, q, canal, status_pagamento, cliente_id, data_ini, data_fim)` (L17)
### `schemas.py` (288 linhas)
- `_validar_int_centavos(v)` (L251)
### `services/__init__.py` (6 linhas)
- `agora_iso()` (L4)
### `services/backup.py` (119 linhas)
- `obter_dir_backups(db_path)` (L11), `executar_backup_sqlite(destino, origem)` (L16), `_rotacionar_backups_automaticos(backups_dir, manter)` (L39), `garantir_backup_diario(manter, db_path)` (L54), `criar_backup_manual(db_path)` (L78), `listar_backups(db_path)` (L94)
### `services/classificador_pastas.py` (302 linhas)
- `obter_regras_padrao()` (L55), `extrair_sigla_set(codigo)` (L60), `_normalizar_regra(regra)` (L72), `carregar_regras_pastas(conn)` (L96), `salvar_regras_pastas(conn, regras)` (L113), `_regra_casa_item(regra, item)` (L130), `_avaliar_item_regras(regras, item)` (L157), `simular_classificacao_pastas(conn, colecao_id, apenas_sem_pasta, apenas_em_estoque)` (L166), `aplicar_classificacao_pastas(conn, itens)` (L250)
### `services/dashboard_insights.py` (222 linhas)
- `_parse_date(valor, fallback)` (L7), `_gerar_meses(ref_date, total_meses)` (L16), `_coletar_alertas(conn, ref_date, dias_defasagem)` (L28), `_coletar_faixas_preco(conn)` (L87), `_coletar_aging(conn, ref_date)` (L126), `_coletar_serie_mensal(conn, ref_date, total_meses)` (L164), `obter_dashboard_insights(conn, meses, dias_defasagem, data_ref)` (L211)
### `services/decklist_match.py` (251 linhas)
- `parsear_linhas_lista(texto)` (L21), `_carregar_estoque_ativo(conn, apenas_com_preco)` (L86), `_ordenar_candidatos(candidatos)` (L119), `_serializar_candidato(item)` (L131), `casar_lista_estoque(conn, texto, apenas_com_preco)` (L146)
### `services/lote_estoque.py` (414 linhas)
- `_agora_preciso_iso()` (L8), `_resolver_observacao(atual, modo, texto)` (L31), `_resolver_quantidade(atual, modo, valor)` (L48), `_carregar_itens_lote(conn, itens_ids)` (L58), `_fmt_valor_amostra(campo, val)` (L81), `_planejar_lote(conn, body)` (L91), `simular_lote_estoque(conn, body)` (L221), `_descrever_lote(body, total_afetados)` (L226), `montar_snapshot_item(a, agora)` (L242), `gravar_undo_snapshot(conn, token, agora, descricao, snapshot_itens)` (L260), `aplicar_lote_estoque(conn, body)` (L271), `obter_ultimo_undo(conn)` (L331), `desfazer_ultimo_lote(conn, token, ignorar_conflitos)` (L346)
### `services/myp_diff.py` (170 linhas)
- `_mesma_variante(loc, csv_it)` (L4), `gerar_diff_estoque_myp(conn, col_id, col_slug, registros)` (L13)
### `services/pedido_myp.py` (198 linhas)
- `_norm(val)` (L5), `_mesma_variante(row, item)` (L9), `_buscar_candidatos_disponiveis(conn)` (L19), `_resolver_item(candidatos, alocados, item)` (L37), `resolver_pedido_myp(conn, payload)` (L144)
### `services/picking.py` (155 linhas)
- `_ordenar_e_formatar_itens(rows)` (L4), `montar_picking_venda(conn, venda_id)` (L39), `montar_picking_reserva(conn, reserva_id)` (L100)
### `services/precificacao.py` (103 linhas)
- `calcular_preco_centavos(referencia_centavos, percentual, piso_centavos, arredondamento_centavos)` (L7), `calcular_preco_lote_item(item, modo, percentual, valor_centavos, piso_centavos, arredondamento_centavos)` (L25), `aplicar_precificacao_lote(conn, colecao_id, body)` (L68)
### `services/radar_precos.py` (154 linhas)
- `analisar_defasagem_precos(conn, limite_abaixo_pct, limite_acima_pct, colecao_id)` (L7), `aplicar_reprecificacao_seletiva(conn, itens_ids, base, percentual, piso_centavos, arredondamento_centavos)` (L109)
### `services/relatorio_mensal.py` (216 linhas)
- `validar_ou_resolver_mes(mes)` (L9), `_fmt_csv_valor(centavos)` (L18), `gerar_relatorio_mensal(conn, mes)` (L23), `gerar_csv_relatorio_mensal(rel)` (L146)
### `services/yugipedia_match.py` (206 linhas)
- `analisar_yugipedia_preview(conn, col_id, col_slug, opcoes_json, registros)` (L7)

## JavaScript & Userscripts
### `static/js/api.js` (100 linhas)
- `esc(s)` (L1), `codigoCurto(cod)` (L9), `fmtBRL(c)` (L13), `fmtNumInput(c)` (L18), `parseBRL(str)` (L23), `toast(msg, erro = false)` (L32), `api(url, opts = {})` (L42), `comBotaoCarregando(btn, fn)` (L56), `atualizarBadgesGlobais()` (L67), `carregarPastas()` (L90), `preencherDatalist(id, arr)` (L97)
### `static/js/clientes.js` (118 linhas)
- `carregarClientes()` (L4), `atualizarSelectsClientes()` (L11), `renderizarTabelaClientes()` (L31), `verVendasDoCliente(clienteId)` (L54), `abrirModalCliente(clienteId, selecionarNaVenda = false)` (L59), `fecharModalCliente()` (L73), `salvarClienteModal()` (L77), `excluirCliente(id)` (L113)
### `static/js/dashboard.js` (312 linhas)
- `renderizarFilaAcao(alertas)` (L8), `renderizarSaudeEstoque(faixas, aging)` (L86), `renderizarGraficosSeAberto()` (L130), `aoAlternarGraficosDashboard(open)` (L139), `abrirDestinoAlertaDashboard(tipo)` (L146), `carregarDashboard(abrirTabFn)` (L165), `irParaSemPreco()` (L223), `obterMesSelecionado()` (L227), `abrirRelatorioMensal()` (L231), `fecharRelatorioMensal()` (L305), `exportarRelatorioMensalCSV()` (L309)
### `static/js/decklist.js` (271 linhas)
- `carregarArquivoDecklist(inputEl)` (L15), `limparDecklist()` (L32), `cruzarListaEstoque(btn = null)` (L44), `formatarOpcaoCandidato(c)` (L72), `atualizarTotaisDecklist()` (L79), `renderizarResultadoDecklist()` (L104), `trocarCandidatoDecklist(idx, candIdxStr)` (L176), `atualizarQtdDecklist(idx, valStr)` (L188), `coletarItensSelecionados()` (L199), `copiarOrcamentoDecklist()` (L220), `enviarDecklistParaVenda()` (L252), `criarReservaDecklist(btn)` (L262)
### `static/js/estoque.js` (362 linhas)
- `abrirSubTabEstoque(nome, btn)` (L15), `carregarColecoes()` (L25), `carregarItensColecao(opts = {})` (L61), `atualizarBadgesColecao()` (L113), `filtrarSemPrecoColecao()` (L134), `ordenarEstoque(col)` (L138), `alterarQuantidadeItem(id, novaQtd, cellEl = null)` (L148), `alterarQtd(id, delta, cellEl = null)` (L171), `salvarCampo(id, payload, opts = {})` (L178), `salvarPreco(id, valStr, opts = {})` (L218), `aplicarPrecificacaoLote(btn)` (L223), `exportarMYP(modo)` (L245), `marcarSincronizado()` (L253), `preencherSelectModal(elId, chaveOpcoes, valorSelecionado)` (L262), `abrirModalVar(itemId)` (L271), `confirmarNovaVariante()` (L320), `fecharModalVar()` (L342), `importarLogSyncRapido(inputEl)` (L346)
### `static/js/estoque_classificador.js` (271 linhas)
- `obterColecaoSelecionadaInfo()` (L22), `renderizarRegrasClassificador()` (L32), `coletarRegrasDoModal()` (L63), `chaveGrupo(pasta, regraId)` (L90), `atualizarBotaoAplicar()` (L94), `renderizarRevisaoClassificador()` (L102), `abrirModalClassificador()` (L165), `fecharModalClassificador()` (L182), `salvarRegrasClassificador(btn)` (L186), `restaurarRegrasClassificador(btn)` (L200), `simularClassificadorPastas(btn)` (L214), `alternarGrupoClassificador(regraId, pastaSugerida, checked)` (L234), `alternarItemClassificador(estoqueItemId, checked)` (L245), `aplicarClassificadorPastas(btn)` (L251)
### `static/js/estoque_filtros.js` (413 linhas)
- `criarFiltrosPadrao()` (L16), `clonarFiltros(origem = {})` (L34), `normTexto(s)` (L45), `carregarVisoesCustom()` (L49), `salvarVisoesCustom()` (L63), `filtrarItensEstoque(itens)` (L74), `coletarDistintos(itens, campo)` (L104), `renderizarGrupoCheckboxes(elId, facetKey, opcoes)` (L113), `atualizarOpcoesPainelFiltros()` (L128), `sincronizarInputsFiltros(skipFocusPreco = false)` (L144), `renderizarBarraVisoes()` (L170), `montarListaChips()` (L182), `renderizarChipsEBadge()` (L205), `sincronizarHashFiltros()` (L228), `restaurarFiltrosDoHash()` (L251), `aplicarAtualizacaoFiltros({ skipFocusPreco = false, renderizar = true } = {})` (L274), `alternarPainelFiltros()` (L285), `aoAlterarFiltroBusca(valor)` (L291), `aoAlterarFiltroPainel()` (L299), `aplicarVisaoEstoque(visaoId, opts = {})` (L322), `limparTodosFiltrosEstoque()` (L331), `salvarVisaoAtualComoPreset()` (L335), `excluirVisaoCustom(id, ev)` (L345), `abrirEstoqueComPreset(presetId, opts = {})` (L353), `inicializarFiltrosEstoque()` (L369)
### `static/js/estoque_grid.js` (343 linhas)
- `infoCodigoLocal(codigo)` (L10), `atualizarIndiceBuscaItem(item)` (L16), `prepararIndicesBuscaEstoque(itens)` (L20), `filtrarEstoqueDebounced()` (L32), `mudarPaginaEstoque(delta)` (L41), `mudarPorPaginaEstoque(valor)` (L51), `renderSpanReadView(item, field, valor)` (L61), `montarHtmlSelectCampo(itemId, campo, chaveOpcoes, valorAtual, larguraPx)` (L68), `montarHtmlSelectRaridade(item)` (L76), `criarLinhaEstoque(i, isGlobal)` (L95), `criarLinhaVazia()` (L136), `renderizarPaginacao(totalFiltrados, inicio, fim)` (L156), `renderizarPaginaEstoque()` (L171), `renderizarTabelaEstoque(manterPagina = false)` (L190), `atualizarLinhaEstoque(id)` (L216), `abrirEdicaoCelula(spanEl)` (L228), `restaurarReadView(td, item, field)` (L241), `inicializarGridEstoque(callbacks)` (L247)
### `static/js/estoque_lote.js` (407 linhas)
- `obterFatiaPaginaAtual()` (L37), `sincronizarSelecaoLoteUI()` (L44), `aoClicarCheckboxItem(id, checked, shiftKey)` (L84), `alternarSelecaoPaginaLote(checked)` (L110), `selecionarTodosFiltradosLote()` (L118), `limparSelecaoLote()` (L123), `renderizarBotaoUltimoUndo()` (L129), `atualizarEstadoUltimoUndo()` (L141), `preencherSelectOpcional(elId, chave)` (L151), `limparPreviewLoteModal()` (L160), `atualizarCamposModalLote()` (L168), `carregarComprasEntradaLote(mostrarTodas = false)` (L188), `aoSelecionarCompraEntrada()` (L214), `abrirModalLoteAcao(tipo)` (L228), `fecharModalLoteAcao()` (L265), `montarPayloadLote()` (L269), `previsualizarLoteAcao(btn)` (L300), `confirmarAplicarLote(btn)` (L333), `exibirFeedbackUndoLote(res)` (L354), `desfazerUltimoLote(tokenOpt = null, ignorarConflitos = false)` (L375)
### `static/js/estoque_preset.js` (168 linhas)
- `carregarPresetSessao()` (L19), `salvarPresetSessao(preset)` (L41), `preencherSelectPreset(elId, chaveOpcoes, valorAtual)` (L50), `popularOpcoesPreset()` (L60), `formatarResumoPilula(p)` (L67), `renderizarPresetSessao()` (L75), `alternarPresetSessao()` (L105), `alternarPainelPreset()` (L113), `atualizarCampoPreset()` (L118), `limparPresetSessao()` (L139), `montarPayloadEntradaComPreset(item, novaQtd, payloadBase = {})` (L145)
### `static/js/financeiro.js` (104 linhas)
- `obterQueryMesFin()` (L3), `carregarFinanceiro()` (L8), `limparMesFinanceiro()` (L12), `carregarCompras()` (L18), `salvarCompra(btn)` (L33), `excluirCompra(id)` (L57), `carregarDespesas()` (L63), `salvarDespesa(btn)` (L78), `excluirDespesa(id)` (L100)
### `static/js/importar.js` (494 linhas)
- `estimarTipoArquivo(nome)` (L5), `fmtTamanhoArquivo(bytes)` (L14), `renderizarFilaImportacao()` (L19), `adicionarArquivosFila(fileList)` (L49), `removerArquivoImportacao(idx)` (L61), `limparFilaImportacao()` (L66), `inicializarDropzoneImportacao()` (L73), `selecionarColecaoPosImportacao(colecaoId)` (L99), `renderizarDiffEstoque(res)` (L108), `enviarCSV(btn)` (L132), `abrirPreviewYugipedia(res, manterFeedback = false)` (L195), `renderizarMapaNaoMapeadas()` (L225), `recalcularRaridadesItemYugi(it)` (L259), `definirMapaRaridade(orig, destino)` (L284), `trocarMatchYugipedia(itemIdx, yugiIdxStr)` (L290), `trocarRaridadePadraoYugi(itemIdx, val)` (L321), `alternarAplicarYugi(itemIdx, checked)` (L329), `marcarTodosYugi(marcar)` (L333), `renderizarPreviewYugipedia()` (L342), `aplicarYugipediaConfirmado(btn)` (L406), `marcarDiffs(soDivergentes)` (L434), `aplicarConciliacao(btn)` (L441), `carregarSyncLogs()` (L476)
### `static/js/main.js` (392 linhas)
- `abrirTab(nome, btn)` (L175)
### `static/js/picking.js` (178 linhas)
- `abrirModalPicking(origem, id)` (L6), `fecharModalPicking()` (L21), `aoMudarFormatoPicking()` (L25), `renderizarSeparacao(doc, is80)` (L31), `renderizarComprovante(doc, is80)` (L94), `renderizarPicking()` (L153), `imprimirPicking()` (L167)
### `static/js/radar_precos.js` (143 linhas)
- `obterItensVisiveisRadar()` (L4), `atualizarContadorSelecao()` (L9), `analisarRadarPrecos(btn = null)` (L18), `renderizarTabelaRadar()` (L38), `alternarSelecaoRadar(id, checked)` (L91), `marcarTodosRadar(marcar)` (L97), `salvarPrecoRadar(id, valStr)` (L106), `aplicarReprecificacaoRadar(btn)` (L119)
### `static/js/reservas.js` (209 linhas)
- `dataValidadePadrao(dias = 3)` (L12), `criarReservaRapida({ cliente_id = null, comprador = '', observacao = '', itens = [] })` (L18), `carregarReservas()` (L47), `converterReservaEmVenda(id)` (L100), `copiarWhatsAppReserva(id)` (L166), `cancelarReserva(id)` (L191), `excluirReserva(id)` (L203)
### `static/js/state.js` (85 linhas)
- `obterListaOpcoes(chave, valorAtual = '')` (L67)
### `static/js/svg_charts.js` (123 linhas)
- `fmtMesCurto(mesIso)` (L11), `renderizarGraficoMensalSVG(serie)` (L17), `renderizarGraficoCapitalSVG(faixas)` (L80)
### `static/js/vendas.js` (651 linhas)
- `abrirSubTabVenda(nome, btn)` (L9), `aoTrocarClienteVenda()` (L19), `alternarCanalVenda()` (L36), `buscarCartasVenda()` (L54), `addCarrinhoIdx(idx)` (L79), `adicionarItensAoCarrinhoExterno(itens)` (L103), `renderCarrinho()` (L134), `atualizarQtdCarrinho(idx, valStr)` (L159), `atualizarPrecoCarrinho(idx, valStr)` (L167), `removerItemCarrinho(idx)` (L175), `ajustarQtdCarrinho(idx, delta)` (L181), `recalcularTaxaPct()` (L189), `atualizarResumoVenda()` (L200), `salvarVenda(btn)` (L217), `cancelarVinculoReserva()` (L275), `salvarComoReserva(btn)` (L281), `obterParamsFiltroVendas()` (L299), `carregarVendasDebounced()` (L316), `limparFiltrosVendas()` (L321), `exportarVendasCSV()` (L329), `carregarVendas()` (L334), `abrirDetalheVenda(vendaId)` (L384), `fecharModalVendaDetalhe()` (L448), `alternarStatusVenda(vendaId, novoStatus, reabrir = false)` (L452), `salvarObsVenda(vendaId)` (L465), `copiarResumoWhatsApp(vendaId)` (L477), `abrirModalImportarPedidoMyp()` (L496), `fecharModalImportarPedidoMyp()` (L517), `lerClipboardPedidoMyp()` (L521), `carregarPedidoMypNaVenda(btn, forcarDuplicado = false)` (L532), `excluirVenda(id, fecharModal = false)` (L643)
### `userscripts/myp_assistido.user.js` v1.7.1 (962 linhas)
- `sleep(ms)` (L17), `limparTexto(el)` (L18), `obterDataLocal()` (L20), `obterHoraLocal()` (L25), `sanitizarNomeArquivo(texto)` (L30), `obterNomeColecao()` (L38), `escaparCSV(v)` (L52), `baixarArquivoCSV(nomeArquivo, linhasArray)` (L57), `parseNumero(str)` (L66), `formatarPrecoParaCampo(valorStr, referenciaStr)` (L74), `extrairOpcoesSelect(selectEl)` (L82), `obterLinhasCarta()` (L89), `exportarCSV()` (L135), `exportarEstoqueCadastrado()` (L166), `parseCSV(texto)` (L190), `normalizarChaveSelect(str)` (L218), `raridadeEquivalente(a, b)` (L266), `resolverOpcaoSelect(selectEl, valorDesejado, { estrito = false, mapaAliases = null } = {})` (L275), `definirSelect(selectEl, valorDesejado, opts = {})` (L305), `preencherInput(inputEl, valor)` (L315), `aguardarSalvamento(row)` (L323), `linhaEstaOcupada(l)` (L338), `encontrarLinhaCorrespondente(linhasPagina, reg, usadasSet)` (L344), `montarLinhaLog(reg, idEstoqueFinal, resultado, detalhe)` (L388), `gerarCSVLog(colecao, logRegistros)` (L407), `processarArquivoCSV(file)` (L424), `atualizarPainelNaoEnviadas(registrosLog)` (L535), `atualizarStatus(msg)` (L639), `criarPainel()` (L641), `normSemAcento(str)` (L691), `parseCentavosMyp(str)` (L695), `mapearIdiomaMyp(title)` (L711), `extrairPedidoVendaMyp()` (L716), `ehPedidoDeVenda(article)` (L874), `abrirModalFallbackJson(jsonStr)` (L883), `criarPainelPedido(article)` (L908), `inicializar()` (L947)
### `userscripts/yugipedia_export.user.js` v1.1 (166 linhas)
- `limparTexto(str)` (L13), `sanitizarNome(str)` (L17), `escaparCSV(v)` (L26), `extrairRaridadesCelula(td)` (L31), `construirGradeTabela(tabela)` (L46), `exportarYugipedia()` (L74), `criarBotao()` (L146)
