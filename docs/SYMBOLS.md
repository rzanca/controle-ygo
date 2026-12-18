# SYMBOLS — Controle YGO + MYP
_Gerado automaticamente em 2026-12-17 22:34 por `scripts/build_context.py`._

## Schema SQLite (tabelas reais)
- **`app_config`**: chave:TEXT, valor_json:TEXT, atualizado_em:TEXT
- **`catalogo_cartas`**: id:INTEGER, colecao_id:INTEGER, idproduto:TEXT, codigo:TEXT, nome:TEXT, qtd_mercado:INTEGER, min_preco_centavos:INTEGER, med_preco_centavos:INTEGER, raridades_possiveis_json:TEXT, atualizado_em:TEXT
- **`clientes`**: id:INTEGER, nome:TEXT, apelido_myp:TEXT, whatsapp:TEXT, cidade:TEXT, observacao:TEXT, criado_em:TEXT, cpf:TEXT, email:TEXT, cep:TEXT, logradouro:TEXT, numero:TEXT, complemento:TEXT, bairro:TEXT, uf:TEXT
- **`colecoes`**: id:INTEGER, nome_slug:TEXT, nome_exibicao:TEXT, jogo:TEXT, opcoes_json:TEXT, ultima_cotacao_em:TEXT
- **`compra_itens`**: id:INTEGER, compra_id:INTEGER, colecao_id:INTEGER, descricao:TEXT, quantidade:INTEGER, valor_centavos:INTEGER
- **`compras_lotes`**: id:INTEGER, data:TEXT, tipo:TEXT, descricao:TEXT, colecao_id:INTEGER, valor_total_centavos:INTEGER, observacao:TEXT, fornecedor:TEXT, frete_centavos:INTEGER, desconto_centavos:INTEGER, jogo:TEXT
- **`despesas_operacionais`**: id:INTEGER, data:TEXT, categoria:TEXT, descricao:TEXT, valor_centavos:INTEGER
- **`estoque_itens`**: id:INTEGER, catalogo_id:INTEGER, idestoque_myp:TEXT, idioma:TEXT, qualidade:TEXT, raridade:TEXT, status:TEXT, quantidade:INTEGER, preco_venda_centavos:INTEGER, observacao:TEXT, precificado_auto:INTEGER, ja_no_myp:INTEGER, sincronizado_myp:INTEGER, atualizado_em:TEXT, entrada_estoque_em:TEXT
- **`lote_undo_snapshot`**: id:INTEGER, token:TEXT, criado_em:TEXT, descricao:TEXT, payload_json:TEXT
- **`reserva_itens`**: id:INTEGER, reserva_id:INTEGER, estoque_item_id:INTEGER, codigo_snapshot:TEXT, nome_snapshot:TEXT, variante_snapshot:TEXT, quantidade:INTEGER, preco_unitario_centavos:INTEGER
- **`reservas`**: id:INTEGER, criado_em:TEXT, valido_ate:TEXT, cliente_id:INTEGER, comprador:TEXT, status:TEXT, observacao:TEXT, venda_id:INTEGER
- **`sync_logs`**: id:INTEGER, data_hora:TEXT, colecao_id:INTEGER, colecao_slug:TEXT, total_ok:INTEGER, total_falhas:INTEGER, total_pendentes:INTEGER, detalhes_json:TEXT
- **`venda_itens`**: id:INTEGER, venda_id:INTEGER, estoque_item_id:INTEGER, codigo_snapshot:TEXT, nome_snapshot:TEXT, variante_snapshot:TEXT, quantidade:INTEGER, preco_unitario_centavos:INTEGER
- **`vendas`**: id:INTEGER, data:TEXT, canal:TEXT, comprador:TEXT, subtotal_cartas_centavos:INTEGER, taxa_myp_centavos:INTEGER, frete_recebido_centavos:INTEGER, frete_custo_real_centavos:INTEGER, custo_embalagem_centavos:INTEGER, liquido_centavos:INTEGER, observacao:TEXT, codigo_rastreio:TEXT, transportadora:TEXT, melhor_envio_order_id:TEXT, melhor_envio_status:TEXT, cliente_id:INTEGER, desconto_centavos:INTEGER, forma_pagamento:TEXT, status_pagamento:TEXT

## Rotas FastAPI
### `app.py` (66 linhas)
- `GET /` -> `index()` (L36)
- `GET /api/backup` -> `baixar_backup()` (L41)
- `GET /api/backups` -> `listar_backups()` (L53)
- `POST /api/backups/agora` -> `criar_backup_agora()` (L58)
### `routers/clientes.py` (115 linhas)
- `GET /api/clientes` -> `listar_clientes()` (L11)
- `POST /api/clientes` -> `criar_cliente()` (L39)
- `PATCH /api/clientes/{cliente_id}` -> `atualizar_cliente()` (L74)
- `DELETE /api/clientes/{cliente_id}` -> `excluir_cliente()` (L112)
### `routers/colecoes.py` (298 linhas)
- `GET /api/colecoes` -> `listar_colecoes()` (L18)
- `PATCH /api/colecoes/{colecao_id}` -> `atualizar_colecao()` (L49)
- `GET /api/colecoes/{colecao_id}/itens` -> `listar_itens_colecao()` (L70)
- `GET /api/colecoes/{colecao_id}/exportar-myp` -> `exportar_myp()` (L123)
- `POST /api/colecoes/{colecao_id}/desempatar-precos` -> `desempatar_precos_colecao()` (L247)
- `POST /api/colecoes/{colecao_id}/marcar-sincronizado` -> `marcar_sincronizado()` (L262)
- `GET /api/sync-logs` -> `listar_sync_logs()` (L282)
### `routers/envios.py` (141 linhas)
- `GET /api/envios/melhor-envio/config` -> `obter_config_melhor_envio()` (L61)
- `PUT /api/envios/melhor-envio/config` -> `salvar_config_melhor_envio()` (L68)
- `POST /api/envios/melhor-envio/cotar` -> `cotar_melhor_envio()` (L77)
- `POST /api/envios/melhor-envio/carrinho` -> `enviar_carrinho_melhor_envio()` (L95)
- `POST /api/envios/vendas/{venda_id}/rastreio` -> `atualizar_rastreio_venda()` (L113)
### `routers/estoque.py` (357 linhas)
- `POST /api/estoque` -> `criar_variante()` (L17)
- `PATCH /api/estoque/{item_id}` -> `atualizar_estoque()` (L37)
- `DELETE /api/estoque/{item_id}` -> `deletar_variante()` (L94)
- `POST /api/estoque/mesclar-duplicadas` -> `mesclar_duplicadas()` (L107)
- `POST /api/colecoes/{colecao_id}/precificar-lote` -> `precificar_lote()` (L198)
- `GET /api/estoque/pastas` -> `listar_pastas()` (L204)
- `GET /api/estoque/busca` -> `buscar_estoque_disponivel()` (L218)
- `GET /api/estoque/global` -> `listar_estoque_global()` (L251)
- `GET /api/estoque/radar-precos` -> `obter_radar_precos()` (L331)
- `POST /api/estoque/reprecificar-selecionados` -> `reprecificar_selecionados()` (L342)
- `POST /api/estoque/casar-lista` -> `casar_lista()` (L355)
### `routers/estoque_lote.py` (100 linhas)
- `POST /api/estoque/lote/preview` -> `preview_lote()` (L32)
- `POST /api/estoque/lote/aplicar` -> `aplicar_lote()` (L38)
- `GET /api/estoque/lote/ultimo-undo` -> `ultimo_undo()` (L44)
- `POST /api/estoque/lote/desfazer` -> `desfazer_lote()` (L51)
- `GET /api/estoque/classificador/regras` -> `obter_regras_classificador()` (L65)
- `PUT /api/estoque/classificador/regras` -> `atualizar_regras_classificador()` (L76)
- `POST /api/estoque/classificador/simular` -> `simular_classificador()` (L86)
- `POST /api/estoque/classificador/aplicar` -> `aplicar_classificador()` (L98)
### `routers/financeiro.py` (318 linhas)
- `GET /api/compras` -> `listar_compras()` (L25)
- `POST /api/compras` -> `criar_compra()` (L39)
- `PATCH /api/compras/{compra_id}` -> `atualizar_compra()` (L48)
- `POST /api/compras/{compra_id}/duplicar` -> `duplicar_compra()` (L57)
- `DELETE /api/compras/{compra_id}` -> `excluir_compra()` (L66)
- `GET /api/despesas` -> `listar_despesas()` (L73)
- `POST /api/despesas` -> `criar_despesa()` (L95)
- `PATCH /api/despesas/{despesa_id}` -> `atualizar_despesa()` (L105)
- `POST /api/despesas/{despesa_id}/duplicar` -> `duplicar_despesa()` (L125)
- `DELETE /api/despesas/{despesa_id}` -> `excluir_despesa()` (L139)
- `GET /api/financeiro/resumo-graficos` -> `resumo_graficos_financeiro()` (L146)
- `GET /api/dashboard` -> `dashboard()` (L152)
- `GET /api/dashboard/insights` -> `dashboard_insights()` (L252)
- `GET /api/financeiro/relatorio-mensal` -> `obter_relatorio_mensal()` (L262)
- `GET /api/financeiro/relatorio-mensal/csv` -> `exportar_relatorio_mensal_csv()` (L271)
- `GET /api/resumo-badges` -> `resumo_badges()` (L288)
### `routers/importacao.py` (546 linhas)
- `POST /api/importar/csv` -> `importar_csv()` (L345)
- `POST /api/importar/lote` -> `importar_lote()` (L365)
- `POST /api/importar/yugipedia/aplicar` -> `aplicar_yugipedia()` (L437)
- `POST /api/importar/estoque/aplicar` -> `aplicar_conciliacao()` (L470)
### `routers/reservas.py` (266 linhas)
- `GET /api/reservas` -> `listar_reservas()` (L17)
- `POST /api/reservas` -> `criar_reserva()` (L77)
- `PATCH /api/reservas/{reserva_id}` -> `atualizar_reserva()` (L151)
- `DELETE /api/reservas/{reserva_id}` -> `excluir_reserva()` (L251)
- `GET /api/reservas/{reserva_id}/picking` -> `obter_picking_reserva()` (L261)
### `routers/vendas.py` (360 linhas)
- `GET /api/vendas` -> `listar_vendas()` (L106)
- `GET /api/vendas/exportar-csv` -> `exportar_vendas_csv()` (L120)
- `POST /api/vendas/importar-pedido-myp` -> `importar_pedido_myp()` (L168)
- `GET /api/vendas/{venda_id}/picking` -> `obter_picking_venda()` (L176)
- `POST /api/vendas` -> `criar_venda()` (L185)
- `PATCH /api/vendas/{venda_id}` -> `atualizar_venda()` (L306)
- `DELETE /api/vendas/{venda_id}` -> `excluir_venda()` (L346)

## Modelos / Classes Python
### `routers/envios.py`
- `PacoteConfigIn` (BaseModel) L12: altura_cm, largura_cm, comprimento_cm, peso_kg, seguro_padrao
- `RemetenteConfigIn` (BaseModel) L20: nome, cpf, email, telefone, cep, logradouro, numero, complemento, bairro, cidade, uf
- `MelhorEnvioConfigIn` (BaseModel) L34: ambiente, token, remetente, pacote_padrao
- `CotarMelhorEnvioIn` (BaseModel) L41: venda_id, cep_destino, pacote
- `CarrinhoMelhorEnvioIn` (BaseModel) L47: venda_id, servico_id, transportadora, pacote
- `RastreioVendaIn` (BaseModel) L54: codigo_rastreio, transportadora, sincronizar_melhor_envio
### `schemas.py`
- `ColecaoUpdate` (BaseModel) L7: jogo, nome_exibicao
- `EstoqueUpdate` (BaseModel) L12: idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, limpar_preco, observacao
- `NovaVariante` (BaseModel) L23: catalogo_id, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, observacao
- `PrecificacaoLote` (BaseModel) L34: base, percentual, piso_centavos, arredondamento_centavos, escopo
- `ReprecificacaoSeletiva` (BaseModel) L42: itens_ids, base, percentual, piso_centavos, arredondamento_centavos
- `AplicarConciliacaoItem` (BaseModel) L50: acao, estoque_item_id, idestoque_myp, idproduto, codigo, nome, idioma, qualidade, raridade, status, quantidade, preco_centavos
- `AplicarConciliacaoPayload` (BaseModel) L67: colecao_id, itens
- `AplicarYugipediaItem` (BaseModel) L72: catalogo_id, raridade_padrao, raridades_possiveis, atualizar_linhas_estoque
- `AplicarYugipediaPayload` (BaseModel) L79: colecao_id, itens
- `CompraItemIn` (BaseModel) L84: colecao_id, descricao, quantidade, valor_centavos
- `CompraCreate` (BaseModel) L96: data, tipo, descricao, colecao_id, valor_total_centavos, observacao, fornecedor, frete_centavos, desconto_centavos, jogo, itens
- `CompraUpdate` (BaseModel) L115: data, tipo, descricao, colecao_id, valor_total_centavos, observacao, fornecedor, frete_centavos, desconto_centavos, jogo, itens
- `CompraDuplicarIn` (BaseModel) L134: data
- `DespesaCreate` (BaseModel) L138: data, categoria, descricao, valor_centavos
- `DespesaUpdate` (BaseModel) L145: data, categoria, descricao, valor_centavos
- `DespesaDuplicarIn` (BaseModel) L157: data
- `ClienteIn` (BaseModel) L161: nome, apelido_myp, whatsapp, cidade, observacao, cpf, email, cep, logradouro, numero, complemento, bairro
- `VendaItemIn` (BaseModel) L177: estoque_item_id, quantidade, preco_unitario_centavos
- `VendaCreate` (BaseModel) L183: data, canal, cliente_id, comprador, salvar_cliente_novo, comprador_dados, codigo_rastreio, transportadora, desconto_centavos, forma_pagamento, status_pagamento, taxa_myp_centavos
- `VendaUpdate` (BaseModel) L205: status_pagamento, forma_pagamento, observacao, cliente_id, comprador
- `PedidoMypCompradorIn` (BaseModel) L213: nome, apelido_myp, cidade, cpf, email, cep, logradouro, numero, complemento, bairro, uf
- `PedidoMypValoresIn` (BaseModel) L227: subtotal_centavos, frete_recebido_centavos, frete_modalidade, taxa_myp_centavos, taxa_pct, liquido_myp_centavos
- `PedidoMypItemIn` (BaseModel) L236: idestoque_myp, idproduto, codigo, nome, idioma, raridade, qualidade, quantidade, preco_unitario_centavos, total_centavos
- `PedidoMypRastreioIn` (BaseModel) L249: codigo_rastreio, transportadora
- `PedidoMypImportIn` (BaseModel) L254: schema_id, pedido_id, data, status_pagamento, comprador, rastreio, valores, itens
- `CasarListaIn` (BaseModel) L267: texto, apenas_com_preco
- `ReservaItemIn` (BaseModel) L272: estoque_item_id, quantidade, preco_unitario_centavos
- `ReservaCreate` (BaseModel) L278: valido_ate, cliente_id, comprador, observacao, itens
- `ReservaUpdate` (BaseModel) L286: status, valido_ate, estender_dias, observacao, cliente_id, comprador, itens
- `ReprecificacaoLoteAcaoIn` (BaseModel) L296: modo, percentual, valor_centavos, piso_centavos, arredondamento_centavos
- `LoteEstoqueIn` (BaseModel) L311: itens_ids, observacao, modo_observacao, idioma, qualidade, raridade, status, quantidade_modo, quantidade_valor, reprecificar, entrada_estoque_em
- `LoteUndoIn` (BaseModel) L341: token, ignorar_conflitos
- `RegraPastaIn` (BaseModel) L352: id, nome, ativa, destino, raridades_termos, preco_min_centavos, preco_max_centavos
- `RegrasPastasPayload` (BaseModel) L367: regras, jogo
- `ClassificadorSimularIn` (BaseModel) L372: colecao_id, apenas_sem_pasta, apenas_em_estoque, jogo
- `ClassificadorAplicarItemIn` (BaseModel) L379: estoque_item_id, pasta
- `ClassificadorAplicarIn` (BaseModel) L384: itens
- `MesclarDuplicadasIn` (BaseModel) L388: itens_ids
### `services/lote_estoque.py`
- `SnapshotNaoEncontradoError` (Exception) L21: 
- `ConflitoUndoError` (Exception) L25: 

## Funções Auxiliares Python
### `app.py` (66 linhas)
- `lifespan(_app)` (L15), `global_exception_handler(request, exc)` (L31)
### `database.py` (447 linhas)
- `get_conn()` (L10), `init_db()` (L18), `parse_centavos(valor)` (L272), `parse_int(valor, default)` (L294), `format_csv_preco(centavos)` (L306), `extrair_slug_colecao(filename)` (L312), `normalizar_texto(texto)` (L320), `normalizar_jogo(jogo)` (L325), `detectar_jogo_por_registros(registros, filename, jogo_manual)` (L330), `normalizar_codigo_carta(codigo)` (L346), `extrair_tags_variante(nome)` (L382), `mapear_raridade_myp_detalhado(raridade_yugipedia, opcoes_myp)` (L429)
### `routers/importacao.py` (546 linhas)
- `_ler_csv_upload(raw_bytes)` (L16), `_garantir_colecao(conn, slug, nome_exibicao, jogo)` (L31), `_processar_sync_log(registros, col_id_forcado, slug)` (L46), `_classificar_csv(headers)` (L190), `_processar_csv_unico(tipo, registros, filename, col_id_forcado, colecao_slug_manual, jogo_manual)` (L205)
### `routers/vendas.py` (360 linhas)
- `consultar_vendas_filtradas(conn, q, canal, status_pagamento, cliente_id, data_ini, data_fim)` (L17)
### `schemas.py` (389 linhas)
- `_validar_int_centavos(v)` (L346)
### `services/__init__.py` (6 linhas)
- `agora_iso()` (L4)
### `services/backup.py` (119 linhas)
- `obter_dir_backups(db_path)` (L11), `executar_backup_sqlite(destino, origem)` (L16), `_rotacionar_backups_automaticos(backups_dir, manter)` (L39), `garantir_backup_diario(manter, db_path)` (L54), `criar_backup_manual(db_path)` (L78), `listar_backups(db_path)` (L94)
### `services/classificador_pastas.py` (374 linhas)
- `_chave_regras_jogo(jogo)` (L106), `obter_regras_padrao(jogo)` (L110), `extrair_sigla_set(codigo)` (L116), `_normalizar_regra(regra)` (L132), `carregar_regras_pastas(conn, jogo)` (L156), `salvar_regras_pastas(conn, regras, jogo)` (L174), `_regra_casa_item(regra, item)` (L192), `_avaliar_item_regras(regras, item)` (L219), `simular_classificacao_pastas(conn, colecao_id, apenas_sem_pasta, apenas_em_estoque, jogo)` (L228), `aplicar_classificacao_pastas(conn, itens)` (L322)
### `services/compras.py` (399 linhas)
- `_gerar_meses(ref_date, total_meses)` (L7), `calcular_rateio_compra(itens, frete_centavos, desconto_centavos)` (L19), `_normalizar_jogo_compra(conn, jogo_raw, itens, colecao_id_pai)` (L57), `calcular_investido_por_colecao(conn)` (L76), `listar_compras_enriquecidas(conn, mes, colecao_id, tipo, jogo, q)` (L108), `_inserir_itens_compra(conn, compra_id, itens)` (L184), `criar_compra_completa(conn, body)` (L201), `atualizar_compra_completa(conn, compra_id, body)` (L242), `duplicar_compra(conn, compra_id, nova_data)` (L307), `obter_resumo_graficos_financeiro(conn, meses)` (L344)
### `services/dashboard_insights.py` (251 linhas)
- `_parse_date(valor, fallback)` (L8), `_gerar_meses(ref_date, total_meses)` (L17), `_coletar_alertas(conn, ref_date, dias_defasagem, jogo)` (L29), `_coletar_faixas_preco(conn, jogo)` (L98), `_coletar_aging(conn, ref_date, jogo)` (L149), `_coletar_serie_mensal(conn, ref_date, total_meses)` (L192), `obter_dashboard_insights(conn, meses, dias_defasagem, data_ref, jogo)` (L239)
### `services/decklist_match.py` (276 linhas)
- `parsear_linhas_lista(texto)` (L24), `_carregar_estoque_ativo(conn, apenas_com_preco)` (L99), `_ordenar_candidatos(candidatos)` (L138), `_serializar_candidato(item)` (L150), `casar_lista_estoque(conn, texto, apenas_com_preco)` (L165)
### `services/lote_estoque.py` (420 linhas)
- `_agora_preciso_iso()` (L8), `_resolver_observacao(atual, modo, texto)` (L31), `_resolver_quantidade(atual, modo, valor)` (L48), `_carregar_itens_lote(conn, itens_ids)` (L58), `_fmt_valor_amostra(campo, val)` (L81), `_planejar_lote(conn, body)` (L91), `simular_lote_estoque(conn, body)` (L221), `_descrever_lote(body, total_afetados)` (L226), `montar_snapshot_item(a, agora)` (L242), `gravar_undo_snapshot(conn, token, agora, descricao, snapshot_itens)` (L260), `aplicar_lote_estoque(conn, body)` (L271), `obter_ultimo_undo(conn)` (L337), `desfazer_ultimo_lote(conn, token, ignorar_conflitos)` (L352)
### `services/melhor_envio.py` (407 linhas)
- `_limpar_digitos(val)` (L43), `_centavos_para_decimal_str(centavos)` (L47), `_centavos_para_float(centavos)` (L52), `_http_json(url, method, headers, payload, timeout)` (L56), `carregar_config_melhor_envio(conn)` (L70), `mascarar_config_melhor_envio(cfg)` (L96), `salvar_config_melhor_envio(conn, dados)` (L109), `_headers_me(cfg)` (L144), `_base_url_me(cfg)` (L157), `montar_payload_cotacao(config, destino_cep, pacote, valor_seguro_centavos)` (L161), `cotar_melhor_envio(conn, destino_cep, venda_id, pacote_override, http_fn)` (L195), `montar_payload_carrinho(config, venda, cliente, itens_venda, servico_id, pacote)` (L250), `enviar_venda_para_carrinho(conn, venda_id, servico_id, transportadora, pacote_override, http_fn)` (L328), `consultar_rastreio_melhor_envio(conn, venda_id, http_fn)` (L382)
### `services/myp_diff.py` (181 linhas)
- `_mesma_variante(loc, csv_it)` (L4), `gerar_diff_estoque_myp(conn, col_id, col_slug, registros)` (L13)
### `services/pedido_myp.py` (230 linhas)
- `_norm(val)` (L5), `_mesma_variante(row, item)` (L9), `_buscar_candidatos_disponiveis(conn)` (L19), `_resolver_item(candidatos, alocados, item)` (L37), `resolver_pedido_myp(conn, payload)` (L152)
### `services/picking.py` (155 linhas)
- `_ordenar_e_formatar_itens(rows)` (L4), `montar_picking_venda(conn, venda_id)` (L39), `montar_picking_reserva(conn, reserva_id)` (L100)
### `services/precificacao.py` (168 linhas)
- `calcular_preco_centavos(referencia_centavos, percentual, piso_centavos, arredondamento_centavos)` (L7), `calcular_preco_lote_item(item, modo, percentual, valor_centavos, piso_centavos, arredondamento_centavos)` (L25), `desempatar_precos_irmas(conn, catalogo_ids, agora)` (L68), `aplicar_precificacao_lote(conn, colecao_id, body)` (L126)
### `services/radar_precos.py` (169 linhas)
- `analisar_defasagem_precos(conn, limite_abaixo_pct, limite_acima_pct, colecao_id, jogo)` (L8), `aplicar_reprecificacao_seletiva(conn, itens_ids, base, percentual, piso_centavos, arredondamento_centavos)` (L117)
### `services/relatorio_mensal.py` (216 linhas)
- `validar_ou_resolver_mes(mes)` (L9), `_fmt_csv_valor(centavos)` (L18), `gerar_relatorio_mensal(conn, mes)` (L23), `gerar_csv_relatorio_mensal(rel)` (L146)
### `services/yugipedia_match.py` (206 linhas)
- `analisar_yugipedia_preview(conn, col_id, col_slug, opcoes_json, registros)` (L7)

## JavaScript & Userscripts
### `static/js/api.js` (104 linhas)
- `esc(s)` (L1), `codigoCurto(cod)` (L9), `fmtBRL(c)` (L17), `fmtNumInput(c)` (L22), `parseBRL(str)` (L27), `toast(msg, erro = false)` (L36), `api(url, opts = {})` (L46), `comBotaoCarregando(btn, fn)` (L60), `atualizarBadgesGlobais()` (L71), `carregarPastas()` (L94), `preencherDatalist(id, arr)` (L101)
### `static/js/clientes.js` (137 linhas)
- `carregarClientes()` (L4), `atualizarSelectsClientes()` (L11), `renderizarTabelaClientes()` (L31), `verVendasDoCliente(clienteId)` (L54), `abrirModalCliente(clienteId, selecionarNaVenda = false)` (L59), `fecharModalCliente()` (L84), `salvarClienteModal()` (L88), `excluirCliente(id)` (L132)
### `static/js/dashboard.js` (318 linhas)
- `renderizarFilaAcao(alertas)` (L8), `renderizarSaudeEstoque(faixas, aging)` (L86), `renderizarGraficosSeAberto()` (L130), `aoAlternarGraficosDashboard(open)` (L139), `abrirDestinoAlertaDashboard(tipo)` (L146), `carregarDashboard(abrirTabFn)` (L165), `irParaSemPreco()` (L229), `obterMesSelecionado()` (L233), `abrirRelatorioMensal()` (L237), `fecharRelatorioMensal()` (L311), `exportarRelatorioMensalCSV()` (L315)
### `static/js/decklist.js` (318 linhas)
- `carregarArquivoDecklist(inputEl)` (L16), `limparDecklist()` (L33), `filtrarResultadoDecklist(aba)` (L48), `cruzarListaEstoque(btn = null)` (L53), `formatarOpcaoCandidato(c)` (L81), `atualizarTotaisDecklist()` (L88), `renderizarResultadoDecklist()` (L113), `trocarCandidatoDecklist(idx, candIdxStr)` (L205), `atualizarQtdDecklist(idx, valStr)` (L217), `coletarItensSelecionados()` (L228), `copiarOrcamentoDecklist()` (L249), `enviarDecklistParaVenda()` (L281), `copiarFaltantesDecklist()` (L291), `criarReservaDecklist(btn)` (L309)
### `static/js/envios.js` (161 linhas)
- `abrirModalMelhorEnvioConfig()` (L4), `fecharModalMelhorEnvioConfig()` (L35), `salvarConfigMelhorEnvio(btn)` (L39), `renderizarBoxEnvioVenda(v)` (L75), `salvarRastreioManualVenda(vendaId)` (L100), `cotarMelhorEnvioVenda(vendaId, btn)` (L113), `enviarCarrinhoMelhorEnvio(vendaId, servicoId, transportadora, btn)` (L137), `atualizarRastreioMelhorEnvio(vendaId, btn)` (L150)
### `static/js/estoque.js` (512 linhas)
- `abrirSubTabEstoque(nome, btn)` (L15), `carregarColecoes()` (L25), `aoMudarJogoEstoque()` (L65), `carregarItensColecao(opts = {})` (L70), `atualizarBadgesColecao()` (L124), `filtrarSemPrecoColecao()` (L145), `ordenarEstoque(col)` (L149), `alterarQuantidadeItem(id, novaQtd, cellEl = null)` (L159), `alterarQtd(id, delta, cellEl = null)` (L182), `salvarCampo(id, payload, opts = {})` (L189), `salvarPreco(id, valStr, opts = {})` (L229), `aplicarPrecificacaoLote(btn)` (L234), `exportarMYP(modo)` (L259), `desempatarPrecosColecao(btn)` (L284), `marcarSincronizado()` (L299), `preencherSelectModal(elId, chaveOpcoes, valorSelecionado)` (L308), `abrirModalVar(itemId)` (L317), `obterIrmasColisaoModalVar()` (L367), `verificarColisaoModalVar()` (L383), `sugerirPrecoDesempateVar()` (L416), `somarNaVarianteExistente(existenteId)` (L430), `confirmarNovaVariante()` (L457), `fecharModalVar()` (L492), `importarLogSyncRapido(inputEl)` (L496)
### `static/js/estoque_classificador.js` (293 linhas)
- `obterColecaoSelecionadaInfo()` (L22), `renderizarRegrasClassificador()` (L32), `coletarRegrasDoModal()` (L63), `chaveGrupo(pasta, regraId)` (L90), `atualizarBotaoAplicar()` (L94), `renderizarRevisaoClassificador()` (L102), `obterJogoClassificadorAtual()` (L165), `aoMudarJogoClassificador(jogo)` (L169), `abrirModalClassificador()` (L177), `fecharModalClassificador()` (L199), `salvarRegrasClassificador(btn)` (L203), `restaurarRegrasClassificador(btn)` (L218), `simularClassificadorPastas(btn)` (L233), `alternarGrupoClassificador(regraId, pastaSugerida, checked)` (L256), `alternarItemClassificador(estoqueItemId, checked)` (L267), `aplicarClassificadorPastas(btn)` (L273)
### `static/js/estoque_filtros.js` (413 linhas)
- `criarFiltrosPadrao()` (L16), `clonarFiltros(origem = {})` (L34), `normTexto(s)` (L45), `carregarVisoesCustom()` (L49), `salvarVisoesCustom()` (L63), `filtrarItensEstoque(itens)` (L74), `coletarDistintos(itens, campo)` (L104), `renderizarGrupoCheckboxes(elId, facetKey, opcoes)` (L113), `atualizarOpcoesPainelFiltros()` (L128), `sincronizarInputsFiltros(skipFocusPreco = false)` (L144), `renderizarBarraVisoes()` (L170), `montarListaChips()` (L182), `renderizarChipsEBadge()` (L205), `sincronizarHashFiltros()` (L228), `restaurarFiltrosDoHash()` (L251), `aplicarAtualizacaoFiltros({ skipFocusPreco = false, renderizar = true } = {})` (L274), `alternarPainelFiltros()` (L285), `aoAlterarFiltroBusca(valor)` (L291), `aoAlterarFiltroPainel()` (L299), `aplicarVisaoEstoque(visaoId, opts = {})` (L322), `limparTodosFiltrosEstoque()` (L331), `salvarVisaoAtualComoPreset()` (L335), `excluirVisaoCustom(id, ev)` (L345), `abrirEstoqueComPreset(presetId, opts = {})` (L353), `inicializarFiltrosEstoque()` (L369)
### `static/js/estoque_grid.js` (358 linhas)
- `infoCodigoLocal(codigo)` (L11), `atualizarIndiceBuscaItem(item)` (L21), `prepararIndicesBuscaEstoque(itens)` (L25), `filtrarEstoqueDebounced()` (L37), `mudarPaginaEstoque(delta)` (L46), `mudarPorPaginaEstoque(valor)` (L56), `renderSpanReadView(item, field, valor)` (L66), `montarHtmlSelectCampo(itemId, campo, chaveOpcoes, valorAtual, larguraPx)` (L73), `montarHtmlSelectRaridade(item)` (L81), `criarLinhaEstoque(i, isGlobal)` (L100), `criarLinhaVazia()` (L147), `renderizarPaginacao(totalFiltrados, inicio, fim)` (L167), `renderizarPaginaEstoque()` (L182), `renderizarTabelaEstoque(manterPagina = false)` (L201), `atualizarLinhaEstoque(id)` (L227), `abrirEdicaoCelula(spanEl)` (L239), `restaurarReadView(td, item, field)` (L252), `inicializarGridEstoque(callbacks)` (L258)
### `static/js/estoque_lote.js` (463 linhas)
- `obterFatiaPaginaAtual()` (L37), `sincronizarSelecaoLoteUI()` (L44), `aoClicarCheckboxItem(id, checked, shiftKey)` (L103), `alternarSelecaoPaginaLote(checked)` (L129), `selecionarTodosFiltradosLote()` (L137), `limparSelecaoLote()` (L142), `renderizarBotaoUltimoUndo()` (L148), `atualizarEstadoUltimoUndo()` (L160), `preencherSelectOpcional(elId, chave)` (L170), `limparPreviewLoteModal()` (L179), `atualizarCamposModalLote()` (L187), `carregarComprasEntradaLote(mostrarTodas = false)` (L207), `aoSelecionarCompraEntrada()` (L233), `abrirModalLoteAcao(tipo)` (L247), `fecharModalLoteAcao()` (L284), `montarPayloadLote()` (L288), `previsualizarLoteAcao(btn)` (L319), `confirmarAplicarLote(btn)` (L352), `mesclarDuplicadasSelecionadas(btn)` (L376), `exibirFeedbackUndoLote(res)` (L410), `desfazerUltimoLote(tokenOpt = null, ignorarConflitos = false)` (L431)
### `static/js/estoque_preset.js` (168 linhas)
- `carregarPresetSessao()` (L19), `salvarPresetSessao(preset)` (L41), `preencherSelectPreset(elId, chaveOpcoes, valorAtual)` (L50), `popularOpcoesPreset()` (L60), `formatarResumoPilula(p)` (L67), `renderizarPresetSessao()` (L75), `alternarPresetSessao()` (L105), `alternarPainelPreset()` (L113), `atualizarCampoPreset()` (L118), `limparPresetSessao()` (L139), `montarPayloadEntradaComPreset(item, novaQtd, payloadBase = {})` (L145)
### `static/js/financeiro.js` (357 linhas)
- `montarQueryCompras()` (L11), `montarQueryDespesas()` (L25), `carregarFinanceiro()` (L37), `limparMesFinanceiro()` (L48), `renderizarItensCompraForm()` (L62), `adicionarItemCompraUI()` (L100), `removerItemCompraUI(idx)` (L111), `atualizarItemCompraUI(idx, campo, valor)` (L116), `atualizarPreviewCompraUI()` (L124), `carregarCompras()` (L139), `editarCompra(id)` (L166), `cancelarEdicaoCompra()` (L193), `salvarCompra(btn)` (L207), `duplicarCompra(id)` (L255), `excluirCompra(id)` (L261), `carregarDespesas()` (L267), `editarDespesa(id)` (L288), `cancelarEdicaoDespesa()` (L300), `salvarDespesa(btn)` (L308), `duplicarDespesa(id)` (L332), `excluirDespesa(id)` (L338), `carregarGraficosFinanceiro()` (L344), `aoAlternarGraficosFinanceiro(open)` (L354)
### `static/js/importar.js` (496 linhas)
- `estimarTipoArquivo(nome)` (L5), `fmtTamanhoArquivo(bytes)` (L14), `renderizarFilaImportacao()` (L19), `adicionarArquivosFila(fileList)` (L49), `removerArquivoImportacao(idx)` (L61), `limparFilaImportacao()` (L66), `inicializarDropzoneImportacao()` (L73), `selecionarColecaoPosImportacao(colecaoId)` (L99), `renderizarDiffEstoque(res)` (L108), `enviarCSV(btn)` (L132), `abrirPreviewYugipedia(res, manterFeedback = false)` (L197), `renderizarMapaNaoMapeadas()` (L227), `recalcularRaridadesItemYugi(it)` (L261), `definirMapaRaridade(orig, destino)` (L286), `trocarMatchYugipedia(itemIdx, yugiIdxStr)` (L292), `trocarRaridadePadraoYugi(itemIdx, val)` (L323), `alternarAplicarYugi(itemIdx, checked)` (L331), `marcarTodosYugi(marcar)` (L335), `renderizarPreviewYugipedia()` (L344), `aplicarYugipediaConfirmado(btn)` (L408), `marcarDiffs(soDivergentes)` (L436), `aplicarConciliacao(btn)` (L443), `carregarSyncLogs()` (L478)
### `static/js/liga_ygo.js` (19 linhas)
- `extrairNomeBuscaLiga(nomeCarta)` (L1), `abrirConsultaLigaYugioh(nomeCarta, codigoCarta = '')` (L14)
### `static/js/main.js` (468 linhas)
- `abrirTab(nome, btn)` (L213)
### `static/js/picking.js` (178 linhas)
- `abrirModalPicking(origem, id)` (L6), `fecharModalPicking()` (L21), `aoMudarFormatoPicking()` (L25), `renderizarSeparacao(doc, is80)` (L31), `renderizarComprovante(doc, is80)` (L94), `renderizarPicking()` (L153), `imprimirPicking()` (L167)
### `static/js/radar_precos.js` (150 linhas)
- `obterItensVisiveisRadar()` (L4), `atualizarContadorSelecao()` (L9), `analisarRadarPrecos(btn = null)` (L18), `renderizarTabelaRadar()` (L38), `alternarSelecaoRadar(id, checked)` (L95), `marcarTodosRadar(marcar)` (L101), `salvarPrecoRadar(id, valStr)` (L110), `aplicarReprecificacaoRadar(btn)` (L123)
### `static/js/reservas.js` (296 linhas)
- `dataValidadePadrao(dias = 3)` (L13), `criarReservaRapida({ cliente_id = null, comprador = '', observacao = '', itens = [] })` (L19), `carregarReservas()` (L48), `converterReservaEmVenda(id)` (L103), `copiarWhatsAppReserva(id)` (L169), `cancelarReserva(id)` (L194), `excluirReserva(id)` (L206), `prorrogarReserva(id, dias = 3)` (L214), `renderizarItensModalEditarReserva()` (L225), `abrirModalEditarReserva(id)` (L241), `fecharModalEditarReserva()` (L257), `ajustarItemReservaModal(idx, val)` (L262), `removerItemReservaModal(idx)` (L267), `salvarEdicaoReserva()` (L274)
### `static/js/state.js` (85 linhas)
- `obterListaOpcoes(chave, valorAtual = '')` (L67)
### `static/js/svg_charts.js` (206 linhas)
- `fmtMesCurto(mesIso)` (L11), `renderizarGraficoMensalSVG(serie)` (L17), `renderizarGraficoCapitalSVG(faixas)` (L80), `renderizarGraficoComprasDespesasSVG(serie)` (L125), `renderizarGraficoCategoriasSVG(categorias)` (L179)
### `static/js/vendas.js` (52 linhas)
- `abrirSubTabVenda(nome, btn)` (L5)
### `static/js/vendas_historico.js` (215 linhas)
- `obterParamsFiltroVendas()` (L7), `carregarVendasDebounced()` (L24), `limparFiltrosVendas()` (L29), `exportarVendasCSV()` (L37), `carregarVendas()` (L42), `abrirDetalheVenda(vendaId)` (L92), `fecharModalVendaDetalhe()` (L159), `alternarStatusVenda(vendaId, novoStatus, reabrir = false)` (L163), `salvarObsVenda(vendaId)` (L176), `copiarResumoWhatsApp(vendaId)` (L188), `excluirVenda(id, fecharModal = false)` (L207)
### `static/js/vendas_myp.js` (150 linhas)
- `abrirModalImportarPedidoMyp()` (L5), `fecharModalImportarPedidoMyp()` (L26), `lerClipboardPedidoMyp()` (L30), `carregarPedidoMypNaVenda(btn, forcarDuplicado = false)` (L41)
### `static/js/vendas_pdv.js` (330 linhas)
- `aoTrocarClienteVenda()` (L9), `alternarCanalVenda()` (L26), `renderizarResultadosBuscaVenda()` (L44), `buscarCartasVenda()` (L60), `aoTeclarBuscaVenda(e)` (L76), `addCarrinhoIdx(idx)` (L100), `adicionarItensAoCarrinhoExterno(itens)` (L129), `renderCarrinho()` (L160), `atualizarQtdCarrinho(idx, valStr)` (L185), `atualizarPrecoCarrinho(idx, valStr)` (L193), `removerItemCarrinho(idx)` (L201), `ajustarQtdCarrinho(idx, delta)` (L207), `recalcularTaxaPct()` (L215), `atualizarResumoVenda()` (L226), `salvarVenda(btn)` (L246), `cancelarVinculoReserva()` (L308), `salvarComoReserva(btn)` (L314)
### `userscripts/myp_assistido.user.js` v1.9.1 (1214 linhas)
- `sleep(ms)` (L17), `limparTexto(el)` (L18), `obterDataLocal()` (L20), `obterHoraLocal()` (L25), `sanitizarNomeArquivo(texto)` (L30), `obterNomeColecao()` (L38), `escaparCSV(v)` (L52), `baixarArquivoCSV(nomeArquivo, linhasArray)` (L57), `parseNumero(str)` (L66), `formatarPrecoParaCampo(valorStr, referenciaStr)` (L74), `extrairOpcoesSelect(selectEl)` (L82), `detectarJogoTelaMyp()` (L89), `montarObjetoLinha(row)` (L97), `obterLinhasCarta()` (L140), `exportarCSV()` (L149), `exportarEstoqueCadastrado()` (L180), `parseCSV(texto)` (L204), `normalizarChaveSelect(str)` (L232), `raridadeEquivalente(a, b)` (L287), `resolverOpcaoSelect(selectEl, valorDesejado, { estrito = false, mapaAliases = null } = {})` (L296), `definirSelect(selectEl, valorDesejado, opts = {})` (L326), `preencherInput(inputEl, valor)` (L336), `lerErroValidacaoLinha(row)` (L344), `aguardarSalvamento(row, { ehZerar = false } = {})` (L360), `linhaEstaOcupada(l)` (L405), `encontrarLinhaCorrespondente(linhasPagina, reg, usadasSet)` (L411), `criarNovaLinhaViaBotaoAdd(linhaRef)` (L473), `montarLinhaLog(reg, idEstoqueFinal, resultado, detalhe)` (L504), `gerarCSVLog(colecao, logRegistros)` (L523), `processarArquivoCSV(file)` (L540), `atualizarPainelNaoEnviadas(registrosLog)` (L653), `atualizarStatus(msg)` (L774), `criarPainel()` (L776), `normSemAcento(str)` (L828), `parseCentavosMyp(str)` (L832), `mapearIdiomaMyp(title)` (L848), `extrairPedidoVendaMyp()` (L853), `ehPedidoDeVenda(article)` (L1124), `abrirModalFallbackJson(jsonStr)` (L1133), `criarPainelPedido(article)` (L1158), `inicializar()` (L1199)
### `userscripts/yugipedia_export.user.js` v1.1 (166 linhas)
- `limparTexto(str)` (L13), `sanitizarNome(str)` (L17), `escaparCSV(v)` (L26), `extrairRaridadesCelula(td)` (L31), `construirGradeTabela(tabela)` (L46), `exportarYugipedia()` (L74), `criarBotao()` (L146)
