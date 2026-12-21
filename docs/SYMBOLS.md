# SYMBOLS — Controle YGO + MYP
_Gerado automaticamente em 2026-12-21 16:43 por `scripts/build_context.py`._

## Schema SQLite (tabelas reais)
- **`app_config`**: chave:TEXT, valor_json:TEXT, atualizado_em:TEXT
- **`bridge_inbox`**: id:INTEGER, tipo:TEXT, colecao_id:INTEGER, referencia_externa:TEXT, titulo:TEXT, resumo_json:TEXT, payload_json:TEXT, status:TEXT, criado_em:TEXT
- **`bridge_jobs`**: id:INTEGER, tipo:TEXT, modo:TEXT, status:TEXT, itens_json:TEXT, indice_atual:INTEGER, resultados_json:TEXT, criado_em:TEXT, atualizado_em:TEXT
- **`catalogo_cartas`**: id:INTEGER, colecao_id:INTEGER, idproduto:TEXT, codigo:TEXT, nome:TEXT, qtd_mercado:INTEGER, min_preco_centavos:INTEGER, med_preco_centavos:INTEGER, raridades_possiveis_json:TEXT, atualizado_em:TEXT
- **`catalogo_livro_ofertas`**: id:INTEGER, catalogo_id:INTEGER, raridade_norm:TEXT, raridade_exibicao:TEXT, qualidade_grupo:TEXT, idioma_grupo:TEXT, qtd_ofertas:INTEGER, qtd_unidades:INTEGER, p1_centavos:INTEGER, p2_centavos:INTEGER, p3_centavos:INTEGER, mediana_top3_centavos:INTEGER, mediana_top5_centavos:INTEGER, ref_anterior_centavos:INTEGER, atualizado_em:TEXT
- **`clientes`**: id:INTEGER, nome:TEXT, apelido_myp:TEXT, whatsapp:TEXT, cidade:TEXT, observacao:TEXT, criado_em:TEXT, cpf:TEXT, email:TEXT, cep:TEXT, logradouro:TEXT, numero:TEXT, complemento:TEXT, bairro:TEXT, uf:TEXT
- **`colecoes`**: id:INTEGER, nome_slug:TEXT, nome_exibicao:TEXT, jogo:TEXT, opcoes_json:TEXT, ultima_cotacao_em:TEXT, myp_idedicao:TEXT, myp_idmarca:TEXT, myp_url:TEXT, yugipedia_url:TEXT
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
### `app.py` (80 linhas)
- `GET /` -> `index()` (L50)
- `GET /api/backup` -> `baixar_backup()` (L55)
- `GET /api/backups` -> `listar_backups()` (L67)
- `POST /api/backups/agora` -> `criar_backup_agora()` (L72)
### `routers/bridge.py` (295 linhas)
- `GET /api/bridge/config` -> `obter_config_bridge()` (L48)
- `PUT /api/bridge/config` -> `salvar_config_bridge()` (L74)
- `POST /api/bridge/config/rotacionar-token` -> `rotacionar_token_bridge()` (L83)
- `GET /api/bridge/inbox` -> `listar_inbox_bridge()` (L92)
- `GET /api/bridge/inbox/{inbox_id}` -> `obter_inbox_bridge()` (L101)
- `PATCH /api/bridge/inbox/{inbox_id}` -> `atualizar_inbox_bridge()` (L110)
- `POST /api/bridge/jobs` -> `criar_job_bridge()` (L119)
- `GET /api/bridge/jobs/ativo` -> `obter_job_ativo_bridge()` (L125)
- `PATCH /api/bridge/jobs/{job_id}` -> `atualizar_job_bridge()` (L131)
- `GET /api/bridge/ping` -> `ping_bridge()` (L147)
- `GET /api/bridge/colecoes` -> `listar_colecoes_bridge()` (L162)
- `POST /api/bridge/myp/sincronizar-colecao` -> `sincronizar_colecao_bridge()` (L193)
- `GET /api/bridge/myp/pendentes` -> `obter_pendentes_bridge()` (L199)
- `POST /api/bridge/myp/confirmar-item` -> `confirmar_item_bridge()` (L223)
- `POST /api/bridge/myp/finalizar-sync` -> `finalizar_sync_bridge()` (L229)
- `GET /api/bridge/myp/fila-cotacao` -> `obter_fila_cotacao_myp_bridge()` (L235)
- `POST /api/bridge/myp/livro-ofertas` -> `importar_livro_ofertas_myp_bridge()` (L257)
- `POST /api/bridge/yugipedia` -> `enviar_yugipedia_bridge()` (L263)
- `POST /api/bridge/inbox/{inbox_id}/vincular-colecao` -> `vincular_colecao_inbox_bridge()` (L272)
- `POST /api/bridge/myp/pedido` -> `receber_pedido_bridge()` (L281)
- `POST /api/bridge/myp/pedidos-status` -> `conferir_status_pedidos_bridge()` (L287)
- `GET /api/bridge/myp/pedido/{pedido_id}/rastreio` -> `obter_rastreio_pedido_myp_bridge()` (L293)
### `routers/clientes.py` (115 linhas)
- `GET /api/clientes` -> `listar_clientes()` (L11)
- `POST /api/clientes` -> `criar_cliente()` (L39)
- `PATCH /api/clientes/{cliente_id}` -> `atualizar_cliente()` (L74)
- `DELETE /api/clientes/{cliente_id}` -> `excluir_cliente()` (L112)
### `routers/colecoes.py` (214 linhas)
- `GET /api/colecoes` -> `listar_colecoes()` (L19)
- `PATCH /api/colecoes/{colecao_id}` -> `atualizar_colecao()` (L50)
- `GET /api/colecoes/{colecao_id}/itens` -> `listar_itens_colecao()` (L71)
- `GET /api/colecoes/{colecao_id}/exportar-myp` -> `exportar_myp()` (L124)
- `POST /api/colecoes/{colecao_id}/desempatar-precos` -> `desempatar_precos_colecao()` (L163)
- `POST /api/colecoes/{colecao_id}/marcar-sincronizado` -> `marcar_sincronizado()` (L178)
- `GET /api/sync-logs` -> `listar_sync_logs()` (L198)
### `routers/envios.py` (145 linhas)
- `GET /api/envios/melhor-envio/config` -> `obter_config_melhor_envio()` (L63)
- `PUT /api/envios/melhor-envio/config` -> `salvar_config_melhor_envio()` (L70)
- `POST /api/envios/melhor-envio/cotar` -> `cotar_melhor_envio()` (L79)
- `POST /api/envios/melhor-envio/carrinho` -> `enviar_carrinho_melhor_envio()` (L98)
- `POST /api/envios/vendas/{venda_id}/rastreio` -> `atualizar_rastreio_venda()` (L117)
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
### `routers/financeiro.py` (322 linhas)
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
### `routers/importacao.py` (584 linhas)
- `POST /api/importar/csv` -> `importar_csv()` (L383)
- `POST /api/importar/lote` -> `importar_lote()` (L403)
- `POST /api/importar/yugipedia/aplicar` -> `aplicar_yugipedia()` (L475)
- `POST /api/importar/estoque/aplicar` -> `aplicar_conciliacao()` (L508)
### `routers/precificacao.py` (93 linhas)
- `GET /api/precificacao/config` -> `obter_config_precificacao()` (L21)
- `PUT /api/precificacao/config` -> `atualizar_config_precificacao()` (L27)
- `POST /api/colecoes/{colecao_id}/precificar-lote/preview` -> `preview_precificacao_lote()` (L33)
- `GET /api/colecoes/{colecao_id}/fila-cotacao` -> `obter_fila_cotacao()` (L42)
- `POST /api/importar/livro-ofertas-json` -> `importar_livro_ofertas_json()` (L78)
### `routers/reservas.py` (266 linhas)
- `GET /api/reservas` -> `listar_reservas()` (L17)
- `POST /api/reservas` -> `criar_reserva()` (L77)
- `PATCH /api/reservas/{reserva_id}` -> `atualizar_reserva()` (L151)
- `DELETE /api/reservas/{reserva_id}` -> `excluir_reserva()` (L251)
- `GET /api/reservas/{reserva_id}/picking` -> `obter_picking_reserva()` (L261)
### `routers/vendas.py` (446 linhas)
- `GET /api/vendas` -> `listar_vendas()` (L106)
- `GET /api/vendas/exportar-csv` -> `exportar_vendas_csv()` (L120)
- `POST /api/vendas/importar-pedido-myp` -> `importar_pedido_myp()` (L168)
- `GET /api/vendas/{venda_id}/picking` -> `obter_picking_venda()` (L176)
- `POST /api/vendas` -> `criar_venda()` (L185)
- `PATCH /api/vendas/{venda_id}` -> `atualizar_venda()` (L352)
- `DELETE /api/vendas/{venda_id}` -> `excluir_venda()` (L432)

## Modelos / Classes Python
### `routers/envios.py`
- `PacoteConfigIn` (BaseModel) L12: altura_cm, largura_cm, comprimento_cm, peso_kg, seguro_padrao
- `RemetenteConfigIn` (BaseModel) L20: nome, cpf, email, telefone, cep, logradouro, numero, complemento, bairro, cidade, uf
- `MelhorEnvioConfigIn` (BaseModel) L34: ambiente, token, remetente, pacote_padrao
- `CotarMelhorEnvioIn` (BaseModel) L41: venda_id, cep_destino, pacote, valor_seguro_centavos
- `CarrinhoMelhorEnvioIn` (BaseModel) L48: venda_id, servico_id, transportadora, pacote, preco_frete_centavos
- `RastreioVendaIn` (BaseModel) L56: codigo_rastreio, transportadora, sincronizar_melhor_envio
### `schemas.py`
- `ColecaoUpdate` (BaseModel) L7: jogo, nome_exibicao
- `EstoqueUpdate` (BaseModel) L12: idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, limpar_preco, observacao
- `NovaVariante` (BaseModel) L23: catalogo_id, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, observacao
- `PrecificacaoLote` (BaseModel) L34: base, percentual, piso_centavos, arredondamento_centavos, escopo, ignorar_multi_raridade, ignorar_raridade_premium, preservar_manuais, max_queda_pct, usar_tiers, itens_ids_permitidos
- `TierPrecificacaoIn` (BaseModel) L48: nome, ate_centavos, base, percentual, piso_centavos, arredondamento_centavos, revisao_manual
- `ConfigPrecificacaoIn` (BaseModel) L58: meu_apelido_myp, taxa_myp_pct, max_queda_pct, bloquear_multi_raridade, preservar_manuais, raridades_premium_ygo, raridades_premium_pkm, fator_qualidade, fator_idioma_outros, tiers_ativos, tiers
- `LivroOfertaItemIn` (BaseModel) L72: raridade, qualidade, idioma, quantidade, preco_centavos, vendedor
- `LivroOfertasJsonIn` (BaseModel) L86: schema_id, colecao_id, jogo, idproduto, codigo, nome, ofertas
- `ReprecificacaoSeletiva` (BaseModel) L97: itens_ids, base, percentual, piso_centavos, arredondamento_centavos
- `AplicarConciliacaoItem` (BaseModel) L105: acao, estoque_item_id, idestoque_myp, idproduto, codigo, nome, idioma, qualidade, raridade, status, quantidade, preco_centavos
- `AplicarConciliacaoPayload` (BaseModel) L122: colecao_id, itens
- `AplicarYugipediaItem` (BaseModel) L127: catalogo_id, raridade_padrao, raridades_possiveis, atualizar_linhas_estoque
- `AplicarYugipediaPayload` (BaseModel) L134: colecao_id, itens
- `CompraItemIn` (BaseModel) L139: colecao_id, descricao, quantidade, valor_centavos
- `CompraCreate` (BaseModel) L151: data, tipo, descricao, colecao_id, valor_total_centavos, observacao, fornecedor, frete_centavos, desconto_centavos, jogo, itens
- `CompraUpdate` (BaseModel) L170: data, tipo, descricao, colecao_id, valor_total_centavos, observacao, fornecedor, frete_centavos, desconto_centavos, jogo, itens
- `CompraDuplicarIn` (BaseModel) L189: data
- `DespesaCreate` (BaseModel) L193: data, categoria, descricao, valor_centavos
- `DespesaUpdate` (BaseModel) L200: data, categoria, descricao, valor_centavos
- `DespesaDuplicarIn` (BaseModel) L212: data
- `ClienteIn` (BaseModel) L216: nome, apelido_myp, whatsapp, cidade, observacao, cpf, email, cep, logradouro, numero, complemento, bairro
- `VendaItemIn` (BaseModel) L232: estoque_item_id, quantidade, preco_unitario_centavos
- `VendaCreate` (BaseModel) L238: data, canal, cliente_id, comprador, salvar_cliente_novo, comprador_dados, codigo_rastreio, transportadora, desconto_centavos, forma_pagamento, status_pagamento, taxa_myp_centavos
- `VendaUpdate` (BaseModel) L260: status_pagamento, forma_pagamento, observacao, cliente_id, comprador, frete_recebido_centavos, frete_custo_real_centavos, custo_embalagem_centavos
- `PedidoMypCompradorIn` (BaseModel) L271: nome, apelido_myp, cidade, cpf, email, cep, logradouro, numero, complemento, bairro, uf
- `PedidoMypValoresIn` (BaseModel) L285: subtotal_centavos, frete_recebido_centavos, frete_modalidade, taxa_myp_centavos, taxa_pct, liquido_myp_centavos
- `PedidoMypItemIn` (BaseModel) L294: idestoque_myp, idproduto, codigo, nome, idioma, raridade, qualidade, quantidade, preco_unitario_centavos, total_centavos
- `PedidoMypRastreioIn` (BaseModel) L307: codigo_rastreio, transportadora
- `PedidoMypImportIn` (BaseModel) L312: schema_id, pedido_id, data, status_pagamento, comprador, rastreio, valores, itens
- `CasarListaIn` (BaseModel) L325: texto, apenas_com_preco
- `ReservaItemIn` (BaseModel) L330: estoque_item_id, quantidade, preco_unitario_centavos
- `ReservaCreate` (BaseModel) L336: valido_ate, cliente_id, comprador, observacao, itens
- `ReservaUpdate` (BaseModel) L344: status, valido_ate, estender_dias, observacao, cliente_id, comprador, itens
- `ReprecificacaoLoteAcaoIn` (BaseModel) L354: modo, percentual, valor_centavos, piso_centavos, arredondamento_centavos
- `LoteEstoqueIn` (BaseModel) L369: itens_ids, observacao, modo_observacao, idioma, qualidade, raridade, status, quantidade_modo, quantidade_valor, reprecificar, entrada_estoque_em
- `LoteUndoIn` (BaseModel) L399: token, ignorar_conflitos
- `RegraPastaIn` (BaseModel) L410: id, nome, ativa, destino, raridades_termos, preco_min_centavos, preco_max_centavos
- `RegrasPastasPayload` (BaseModel) L425: regras, jogo
- `ClassificadorSimularIn` (BaseModel) L430: colecao_id, apenas_sem_pasta, apenas_em_estoque, jogo
- `ClassificadorAplicarItemIn` (BaseModel) L437: estoque_item_id, pasta
- `ClassificadorAplicarIn` (BaseModel) L442: itens
- `MesclarDuplicadasIn` (BaseModel) L446: itens_ids
- `BridgeConfigUpdateIn` (BaseModel) L450: ativo, backup_antes_mutacao
- `BridgeInboxPatchIn` (BaseModel) L455: status, colecao_id
- `BridgeJobCreateIn` (BaseModel) L460: tipo, modo, itens
- `BridgeJobPatchIn` (BaseModel) L466: status, indice_atual, resultados, resultado_append
- `BridgeSyncColecaoIn` (BaseModel) L473: colecao_id, nome_slug, nome_exibicao, jogo, myp_idedicao, myp_idmarca, myp_url, opcoes, catalogo, estoque_cadastrado
- `BridgeConfirmarItemIn` (BaseModel) L486: item_id_local, idestoque_final, idproduto, codigo, nome, idioma, qualidade, raridade, status, quantidade, preco, acao
- `BridgeFinalizarSyncIn` (BaseModel) L504: colecao_id, colecao_slug, detalhes
- `BridgeLivroOfertasIn` (BaseModel) L510: colecao_id, myp_idedicao, nome_slug, registros
- `BridgeYugipediaIn` (BaseModel) L517: colecao_id, nome_set, yugipedia_url, registros
- `BridgeVincularColecaoIn` (BaseModel) L524: colecao_id
- `BridgePedidoStatusItemIn` (BaseModel) L528: pedido_id, data, comprador, status_myp, status_pagamento, valor_centavos, url
- `BridgePedidosStatusIn` (BaseModel) L543: pedidos
### `services/bridge.py`
- `BridgeDisabledError` (Exception) L12: 
- `BridgeAuthError` (Exception) L16: 
### `services/lote_estoque.py`
- `SnapshotNaoEncontradoError` (Exception) L21: 
- `ConflitoUndoError` (Exception) L25: 

## Funções Auxiliares Python
### `app.py` (80 linhas)
- `lifespan(_app)` (L16), `global_exception_handler(request, exc)` (L45)
### `database.py` (500 linhas)
- `get_conn()` (L10), `init_db()` (L18), `parse_centavos(valor)` (L325), `parse_int(valor, default)` (L347), `format_csv_preco(centavos)` (L359), `extrair_slug_colecao(filename)` (L365), `normalizar_texto(texto)` (L373), `normalizar_jogo(jogo)` (L378), `detectar_jogo_por_registros(registros, filename, jogo_manual)` (L383), `normalizar_codigo_carta(codigo)` (L399), `extrair_tags_variante(nome)` (L435), `mapear_raridade_myp_detalhado(raridade_yugipedia, opcoes_myp)` (L482)
### `routers/bridge.py` (295 linhas)
- `exigir_token_bridge(x_ygo_bridge_token)` (L25), `exigir_local_ou_token_bridge(request, x_ygo_bridge_token)` (L37)
### `routers/importacao.py` (584 linhas)
- `_ler_csv_upload(raw_bytes)` (L16), `_garantir_colecao(conn, slug, nome_exibicao, jogo)` (L31), `aplicar_resultado_sync_item(conn, reg, col_id_forcado, agora)` (L46), `_processar_sync_log(registros, col_id_forcado, slug)` (L159), `_classificar_csv(headers)` (L214), `_processar_csv_unico(tipo, registros, filename, col_id_forcado, colecao_slug_manual, jogo_manual)` (L231)
### `routers/vendas.py` (446 linhas)
- `consultar_vendas_filtradas(conn, q, canal, status_pagamento, cliente_id, data_ini, data_fim)` (L17)
### `schemas.py` (544 linhas)
- `_validar_int_centavos(v)` (L404)
### `services/__init__.py` (6 linhas)
- `agora_iso()` (L4)
### `services/backup.py` (173 linhas)
- `obter_dir_backups(db_path)` (L13), `executar_backup_sqlite(destino, origem)` (L18), `_rotacionar_backups_automaticos(backups_dir, manter)` (L41), `garantir_backup_diario(manter, db_path)` (L56), `criar_backup_manual(db_path)` (L80), `_sanitizar_motivo_backup(motivo)` (L96), `_rotacionar_backups_bridge(backups_dir, manter)` (L101), `criar_backup_pre_mutacao(motivo, manter, db_path)` (L116), `listar_backups(db_path)` (L143)
### `services/bridge.py` (342 linhas)
- `_salvar_config_bridge(conn, cfg)` (L20), `obter_ou_criar_config_bridge(conn)` (L40), `mascarar_config_bridge(cfg, revelar_token)` (L64), `atualizar_config_bridge(conn, dados)` (L83), `rotacionar_token_bridge(conn)` (L92), `validar_token_bridge(conn, header_token)` (L98), `garantir_backup_se_ativo(conn, motivo)` (L108), `criar_ou_atualizar_inbox(conn, tipo, titulo, payload, resumo, colecao_id, referencia_externa, substituir_pendente_mesma_colecao, substituir_pendente_mesma_ref)` (L115), `contar_inbox_pendentes_por_tipo(conn)` (L172), `listar_inbox(conn, status, tipo)` (L185), `obter_inbox_detalhe(conn, inbox_id)` (L221), `atualizar_inbox_status(conn, inbox_id, status, colecao_id)` (L248), `_decodificar_job(row)` (L262), `criar_job(conn, tipo, modo, itens)` (L277), `obter_job_ativo(conn)` (L299), `atualizar_job(conn, job_id, status, indice_atual, resultados, resultado_append)` (L310)
### `services/bridge_myp.py` (335 linhas)
- `resolver_colecao_bridge(conn, colecao_id, myp_idedicao, nome_slug)` (L20), `_detectar_jogo_sync(body)` (L43), `_parse_preco_catalogo(reg, chave_centavos, chave_str)` (L52), `sincronizar_colecao_myp_bridge(conn, body)` (L61), `obter_pendentes_myp_bridge(conn, colecao_id, myp_idedicao, nome_slug, modo, criar_backup)` (L215), `confirmar_item_myp_bridge(conn, body)` (L238), `finalizar_sync_myp_bridge(conn, body)` (L251), `obter_fila_cotacao_bridge(conn, colecao_id, myp_idedicao, nome_slug, modo, min_preco_centavos)` (L295), `importar_livro_ofertas_bridge(conn, body)` (L314)
### `services/bridge_pedidos.py` (341 linhas)
- `_extrair_chaves_yugipedia(registros)` (L14), `_auto_resolver_colecao_yugipedia(conn, yugipedia_url, registros)` (L30), `processar_yugipedia_bridge(conn, body)` (L87), `vincular_colecao_inbox_yugipedia(conn, inbox_id, colecao_id)` (L149), `receber_pedido_myp_bridge(conn, body)` (L189), `conferir_pedidos_status_bridge(conn, body)` (L247), `obter_rastreio_pedido_bridge(conn, pedido_id)` (L319)
### `services/classificador_pastas.py` (374 linhas)
- `_chave_regras_jogo(jogo)` (L106), `obter_regras_padrao(jogo)` (L110), `extrair_sigla_set(codigo)` (L116), `_normalizar_regra(regra)` (L132), `carregar_regras_pastas(conn, jogo)` (L156), `salvar_regras_pastas(conn, regras, jogo)` (L174), `_regra_casa_item(regra, item)` (L192), `_avaliar_item_regras(regras, item)` (L219), `simular_classificacao_pastas(conn, colecao_id, apenas_sem_pasta, apenas_em_estoque, jogo)` (L228), `aplicar_classificacao_pastas(conn, itens)` (L322)
### `services/compras.py` (399 linhas)
- `_gerar_meses(ref_date, total_meses)` (L7), `calcular_rateio_compra(itens, frete_centavos, desconto_centavos)` (L19), `_normalizar_jogo_compra(conn, jogo_raw, itens, colecao_id_pai)` (L57), `calcular_investido_por_colecao(conn)` (L76), `listar_compras_enriquecidas(conn, mes, colecao_id, tipo, jogo, q)` (L108), `_inserir_itens_compra(conn, compra_id, itens)` (L184), `criar_compra_completa(conn, body)` (L201), `atualizar_compra_completa(conn, compra_id, body)` (L242), `duplicar_compra(conn, compra_id, nova_data)` (L307), `obter_resumo_graficos_financeiro(conn, meses)` (L344)
### `services/dashboard_insights.py` (251 linhas)
- `_parse_date(valor, fallback)` (L8), `_gerar_meses(ref_date, total_meses)` (L17), `_coletar_alertas(conn, ref_date, dias_defasagem, jogo)` (L29), `_coletar_faixas_preco(conn, jogo)` (L98), `_coletar_aging(conn, ref_date, jogo)` (L149), `_coletar_serie_mensal(conn, ref_date, total_meses)` (L192), `obter_dashboard_insights(conn, meses, dias_defasagem, data_ref, jogo)` (L239)
### `services/decklist_match.py` (276 linhas)
- `parsear_linhas_lista(texto)` (L24), `_carregar_estoque_ativo(conn, apenas_com_preco)` (L99), `_ordenar_candidatos(candidatos)` (L138), `_serializar_candidato(item)` (L150), `casar_lista_estoque(conn, texto, apenas_com_preco)` (L165)
### `services/livro_ofertas.py` (744 linhas)
- `normalizar_raridade_chave(raridade)` (L123), `classificar_qualidade_grupo(qualidade)` (L141), `classificar_idioma_grupo(idioma)` (L158), `carregar_config_precificacao(conn)` (L169), `salvar_config_precificacao(conn, dados)` (L207), `eh_raridade_premium(raridade, jogo, cfg)` (L239), `eh_codigo_multi_raridade(raridades_possiveis, qtd_raridades_estoque)` (L248), `_calcular_mediana_centavos(precos)` (L255), `_multiplicar_fator_centavos(centavos, fator)` (L268), `_resolver_catalogo_id(conn, idproduto, codigo, colecao_id_forcado)` (L273), `_metricas_ofertas(ofertas)` (L303), `_upsert_livro_bucket(conn, catalogo_id, raridade_norm, raridade_exibicao, qualidade_grupo, idioma_grupo, ofertas, agora)` (L324), `importar_livro_ofertas_registros(conn, registros, colecao_id_forcado, meu_apelido_override)` (L391), `carregar_mapa_livro(conn, catalogo_ids)` (L477), `_extrair_valor_bucket(bucket, base)` (L495), `_buscar_bucket(rows, rar_norm, qual, idi)` (L508), `resolver_referencia_item(livro_rows, item, base, cfg, ignorar_multi_raridade, ignorar_raridade_premium)` (L515), `gerar_fila_cotacao_colecao(conn, colecao_id, modo, min_preco_centavos)` (L655)
### `services/lote_estoque.py` (420 linhas)
- `_agora_preciso_iso()` (L8), `_resolver_observacao(atual, modo, texto)` (L31), `_resolver_quantidade(atual, modo, valor)` (L48), `_carregar_itens_lote(conn, itens_ids)` (L58), `_fmt_valor_amostra(campo, val)` (L81), `_planejar_lote(conn, body)` (L91), `simular_lote_estoque(conn, body)` (L221), `_descrever_lote(body, total_afetados)` (L226), `montar_snapshot_item(a, agora)` (L242), `gravar_undo_snapshot(conn, token, agora, descricao, snapshot_itens)` (L260), `aplicar_lote_estoque(conn, body)` (L271), `obter_ultimo_undo(conn)` (L337), `desfazer_ultimo_lote(conn, token, ignorar_conflitos)` (L352)
### `services/melhor_envio.py` (469 linhas)
- `_limpar_digitos(val)` (L43), `_centavos_para_decimal_str(centavos)` (L47), `_centavos_para_float(centavos)` (L52), `_http_json(url, method, headers, payload, timeout)` (L56), `carregar_config_melhor_envio(conn)` (L70), `mascarar_config_melhor_envio(cfg)` (L96), `salvar_config_melhor_envio(conn, dados)` (L109), `_headers_me(cfg)` (L144), `_base_url_me(cfg)` (L157), `montar_payload_cotacao(config, destino_cep, pacote, valor_seguro_centavos)` (L161), `cotar_melhor_envio(conn, destino_cep, venda_id, pacote_override, http_fn, valor_seguro_centavos)` (L195), `montar_payload_carrinho(config, venda, cliente, itens_venda, servico_id, pacote)` (L253), `enviar_venda_para_carrinho(conn, venda_id, servico_id, transportadora, pacote_override, http_fn, preco_frete_centavos)` (L351), `consultar_rastreio_melhor_envio(conn, venda_id, http_fn)` (L444)
### `services/myp_diff.py` (181 linhas)
- `_mesma_variante(loc, csv_it)` (L4), `gerar_diff_estoque_myp(conn, col_id, col_slug, registros)` (L13)
### `services/myp_upload.py` (139 linhas)
- `montar_lote_upload_myp(conn, colecao_id, modo)` (L4)
### `services/pedido_myp.py` (230 linhas)
- `_norm(val)` (L5), `_mesma_variante(row, item)` (L9), `_buscar_candidatos_disponiveis(conn)` (L19), `_resolver_item(candidatos, alocados, item)` (L37), `resolver_pedido_myp(conn, payload)` (L152)
### `services/picking.py` (155 linhas)
- `_ordenar_e_formatar_itens(rows)` (L4), `montar_picking_venda(conn, venda_id)` (L39), `montar_picking_reserva(conn, reserva_id)` (L100)
### `services/precificacao.py` (384 linhas)
- `calcular_preco_centavos(referencia_centavos, percentual, piso_centavos, arredondamento_centavos)` (L14), `_calcular_liquido_estimado(preco_centavos, taxa_pct)` (L32), `_selecionar_tier(ref_centavos, tiers)` (L39), `calcular_preco_lote_item(item, modo, percentual, valor_centavos, piso_centavos, arredondamento_centavos)` (L49), `desempatar_precos_irmas(conn, catalogo_ids, agora)` (L92), `simular_precificacao_lote(conn, colecao_id, body)` (L150), `aplicar_precificacao_lote(conn, colecao_id, body)` (L326)
### `services/radar_precos.py` (274 linhas)
- `analisar_defasagem_precos(conn, limite_abaixo_pct, limite_acima_pct, colecao_id, jogo)` (L17), `aplicar_reprecificacao_seletiva(conn, itens_ids, base, percentual, piso_centavos, arredondamento_centavos)` (L187)
### `services/relatorio_mensal.py` (216 linhas)
- `validar_ou_resolver_mes(mes)` (L9), `_fmt_csv_valor(centavos)` (L18), `gerar_relatorio_mensal(conn, mes)` (L23), `gerar_csv_relatorio_mensal(rel)` (L146)
### `services/yugipedia_match.py` (206 linhas)
- `analisar_yugipedia_preview(conn, col_id, col_slug, opcoes_json, registros)` (L7)

## JavaScript & Userscripts
### `static/js/api.js` (110 linhas)
- `esc(s)` (L1), `codigoCurto(cod)` (L9), `fmtBRL(c)` (L17), `fmtNumInput(c)` (L22), `parseBRL(str)` (L27), `toast(msg, erro = false)` (L36), `api(url, opts = {})` (L46), `comBotaoCarregando(btn, fn)` (L60), `atualizarBadgesGlobais()` (L71), `carregarPastas()` (L100), `preencherDatalist(id, arr)` (L107)
### `static/js/bridge.js` (337 linhas)
- `_fmtTamanho(bytes)` (L9), `_badgeTipoInbox(tipo)` (L16), `_resumoTextoInbox(it)` (L23), `_renderBackupsPreBridge(lista)` (L39), `_renderInboxBridge(itens)` (L51), `_renderColecoesJob(colecoes)` (L103), `_renderJobAtivo(job)` (L119), `carregarPainelBridge()` (L146), `abrirModalBridge()` (L168), `fecharModalBridge()` (L174), `salvarConfigBridge(btn)` (L179), `mostrarCopiarTokenBridge(btn)` (L194), `rotacionarTokenBridge(btn)` (L211), `_consumirInboxEFechar(inboxId)` (L224), `abrirItemInboxBridge(inboxId, btn)` (L234), `vincularEAbrirYugiInbox(inboxId, btn)` (L257), `descartarInboxBridge(inboxId, btn)` (L274), `criarJobBridge(tipo, btn)` (L287), `alternarPausaJobBridge(jobId, novoStatus, btn)` (L315), `abortarJobBridge(jobId, btn)` (L326)
### `static/js/clientes.js` (137 linhas)
- `carregarClientes()` (L4), `atualizarSelectsClientes()` (L11), `renderizarTabelaClientes()` (L31), `verVendasDoCliente(clienteId)` (L54), `abrirModalCliente(clienteId, selecionarNaVenda = false)` (L59), `fecharModalCliente()` (L84), `salvarClienteModal()` (L88), `excluirCliente(id)` (L132)
### `static/js/dashboard.js` (318 linhas)
- `renderizarFilaAcao(alertas)` (L8), `renderizarSaudeEstoque(faixas, aging)` (L86), `renderizarGraficosSeAberto()` (L130), `aoAlternarGraficosDashboard(open)` (L139), `abrirDestinoAlertaDashboard(tipo)` (L146), `carregarDashboard(abrirTabFn)` (L165), `irParaSemPreco()` (L229), `obterMesSelecionado()` (L233), `abrirRelatorioMensal()` (L237), `fecharRelatorioMensal()` (L311), `exportarRelatorioMensalCSV()` (L315)
### `static/js/decklist.js` (318 linhas)
- `carregarArquivoDecklist(inputEl)` (L16), `limparDecklist()` (L33), `filtrarResultadoDecklist(aba)` (L48), `cruzarListaEstoque(btn = null)` (L53), `formatarOpcaoCandidato(c)` (L81), `atualizarTotaisDecklist()` (L88), `renderizarResultadoDecklist()` (L113), `trocarCandidatoDecklist(idx, candIdxStr)` (L205), `atualizarQtdDecklist(idx, valStr)` (L217), `coletarItensSelecionados()` (L228), `copiarOrcamentoDecklist()` (L249), `enviarDecklistParaVenda()` (L281), `copiarFaltantesDecklist()` (L291), `criarReservaDecklist(btn)` (L309)
### `static/js/envios.js` (296 linhas)
- `abrirModalMelhorEnvioConfig()` (L6), `fecharModalMelhorEnvioConfig()` (L37), `salvarConfigMelhorEnvio(btn)` (L41), `cotarMelhorEnvioPdv(btn)` (L77), `aplicarCotacaoMelhorEnvioPdv(servicoId, transportadora, precoCentavos)` (L122), `limparCotacaoMelhorEnvioPdv()` (L149), `renderizarBoxEnvioVenda(v)` (L158), `salvarFreteVenda(vendaId)` (L188), `salvarRastreioManualVenda(vendaId)` (L205), `cotarMelhorEnvioVenda(vendaId, btn)` (L218), `aplicarFreteCotacaoVenda(vendaId, precoCentavos, transportadora, btn)` (L248), `enviarCarrinhoMelhorEnvio(vendaId, servicoId, transportadora, precoFreteCentavos = null, btn = null)` (L269), `atualizarRastreioMelhorEnvio(vendaId, btn)` (L285)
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
### `static/js/main.js` (544 linhas)
- `abrirTab(nome, btn)` (L247)
### `static/js/picking.js` (178 linhas)
- `abrirModalPicking(origem, id)` (L6), `fecharModalPicking()` (L21), `aoMudarFormatoPicking()` (L25), `renderizarSeparacao(doc, is80)` (L31), `renderizarComprovante(doc, is80)` (L94), `renderizarPicking()` (L153), `imprimirPicking()` (L167)
### `static/js/precificacao.js` (309 linhas)
- `coletarParamsPrecificacaoLote()` (L9), `renderizarBadgeStatusPreview(status)` (L26), `atualizarContadorPreviewPrec()` (L35), `renderizarTabelaPreviewPrec(res)` (L40), `abrirPreviewPrecificacaoLote(btn = null)` (L98), `fecharModalPreviewPrec()` (L122), `alternarItemPreviewPrec(id, checked)` (L127), `marcarTodosPreviewPrec(marcar)` (L133), `confirmarPrecificacaoLotePreview(btn)` (L151), `abrirModalConfigPrecificacao()` (L177), `fecharModalConfigPrecificacao()` (L193), `salvarConfigPrecificacao(btn)` (L198), `exportarFilaCotacao(btn)` (L233), `abrirModalImportarLivroMyp()` (L263), `fecharModalImportarLivroMyp()` (L268), `lerClipboardLivroMyp()` (L273), `importarLivroMypJson(btn)` (L283)
### `static/js/radar_precos.js` (158 linhas)
- `obterItensVisiveisRadar()` (L4), `atualizarContadorSelecao()` (L9), `analisarRadarPrecos(btn = null)` (L18), `renderizarTabelaRadar()` (L38), `alternarSelecaoRadar(id, checked)` (L103), `marcarTodosRadar(marcar)` (L109), `salvarPrecoRadar(id, valStr)` (L118), `aplicarReprecificacaoRadar(btn)` (L131)
### `static/js/reservas.js` (296 linhas)
- `dataValidadePadrao(dias = 3)` (L13), `criarReservaRapida({ cliente_id = null, comprador = '', observacao = '', itens = [] })` (L19), `carregarReservas()` (L48), `converterReservaEmVenda(id)` (L103), `copiarWhatsAppReserva(id)` (L169), `cancelarReserva(id)` (L194), `excluirReserva(id)` (L206), `prorrogarReserva(id, dias = 3)` (L214), `renderizarItensModalEditarReserva()` (L225), `abrirModalEditarReserva(id)` (L241), `fecharModalEditarReserva()` (L257), `ajustarItemReservaModal(idx, val)` (L262), `removerItemReservaModal(idx)` (L267), `salvarEdicaoReserva()` (L274)
### `static/js/state.js` (86 linhas)
- `obterListaOpcoes(chave, valorAtual = '')` (L68)
### `static/js/svg_charts.js` (206 linhas)
- `fmtMesCurto(mesIso)` (L11), `renderizarGraficoMensalSVG(serie)` (L17), `renderizarGraficoCapitalSVG(faixas)` (L80), `renderizarGraficoComprasDespesasSVG(serie)` (L125), `renderizarGraficoCategoriasSVG(categorias)` (L179)
### `static/js/vendas.js` (52 linhas)
- `abrirSubTabVenda(nome, btn)` (L5)
### `static/js/vendas_historico.js` (215 linhas)
- `obterParamsFiltroVendas()` (L7), `carregarVendasDebounced()` (L24), `limparFiltrosVendas()` (L29), `exportarVendasCSV()` (L37), `carregarVendas()` (L42), `abrirDetalheVenda(vendaId)` (L92), `fecharModalVendaDetalhe()` (L159), `alternarStatusVenda(vendaId, novoStatus, reabrir = false)` (L163), `salvarObsVenda(vendaId)` (L176), `copiarResumoWhatsApp(vendaId)` (L188), `excluirVenda(id, fecharModal = false)` (L207)
### `static/js/vendas_myp.js` (158 linhas)
- `abrirModalImportarPedidoMyp()` (L5), `fecharModalImportarPedidoMyp()` (L26), `lerClipboardPedidoMyp()` (L30), `aplicarPedidoMypResolvidoNaVenda(res)` (L41), `carregarPedidoMypNaVenda(btn, forcarDuplicado = false)` (L125)
### `static/js/vendas_pdv.js` (370 linhas)
- `aoTrocarClienteVenda()` (L9), `alternarCanalVenda()` (L37), `renderizarResultadosBuscaVenda()` (L55), `buscarCartasVenda()` (L71), `aoTeclarBuscaVenda(e)` (L87), `addCarrinhoIdx(idx)` (L111), `adicionarItensAoCarrinhoExterno(itens)` (L140), `renderCarrinho()` (L171), `atualizarQtdCarrinho(idx, valStr)` (L196), `atualizarPrecoCarrinho(idx, valStr)` (L204), `removerItemCarrinho(idx)` (L212), `ajustarQtdCarrinho(idx, delta)` (L218), `recalcularTaxaPct()` (L226), `atualizarResumoVenda()` (L237), `salvarVenda(btn)` (L257), `cancelarVinculoReserva()` (L348), `salvarComoReserva(btn)` (L354)
### `userscripts/myp_assistido.user.js` v2.1.0 (2523 linhas)
- `obterBridgeUrl()` (L24), `obterBridgeToken()` (L28), `bridgeApi(method, path, payload = null)` (L32), `htmlEhDesafioOuLogin(htmlText, respUrl = '')` (L72), `criarBlocoConfigBridgeHtml(prefix)` (L78), `ligarEventosConfigBridge(prefix, onConectado = null)` (L88), `sleep(ms)` (L121), `limparTexto(el)` (L122), `obterDataLocal()` (L124), `obterHoraLocal()` (L129), `sanitizarNomeArquivo(texto)` (L134), `obterNomeColecao()` (L142), `escaparCSV(v)` (L156), `baixarArquivoCSV(nomeArquivo, linhasArray)` (L161), `parseNumero(str)` (L170), `formatarPrecoParaCampo(valorStr, referenciaStr)` (L178), `extrairOpcoesSelect(selectEl)` (L186), `detectarJogoTelaMyp()` (L193), `montarObjetoLinha(row)` (L201), `obterLinhasCarta()` (L244), `exportarCSV()` (L253), `exportarEstoqueCadastrado()` (L284), `parseCSV(texto)` (L308), `normalizarChaveSelect(str)` (L336), `raridadeEquivalente(a, b)` (L391), `resolverOpcaoSelect(selectEl, valorDesejado, { estrito = false, mapaAliases = null } = {})` (L400), `definirSelect(selectEl, valorDesejado, opts = {})` (L430), `preencherInput(inputEl, valor)` (L440), `lerErroValidacaoLinha(row)` (L448), `aguardarSalvamento(row, { ehZerar = false } = {})` (L464), `linhaEstaOcupada(l)` (L509), `encontrarLinhaCorrespondente(linhasPagina, reg, usadasSet)` (L515), `criarNovaLinhaViaBotaoAdd(linhaRef)` (L577), `montarLinhaLog(reg, idEstoqueFinal, resultado, detalhe)` (L608), `gerarCSVLog(colecao, logRegistros, { baixar = true } = {})` (L627), `processarArquivoCSV(file)` (L644), `atualizarPainelNaoEnviadas(registrosLog)` (L757), `atualizarStatus(msg)` (L878), `criarPainel()` (L880), `normSemAcento(str)` (L973), `parseCentavosMyp(str)` (L977), `mapearIdiomaMyp(title)` (L993), `extrairPedidoVendaMyp()` (L998), `ehPedidoDeVenda(article)` (L1269), `abrirModalFallbackJson(jsonStr)` (L1278), `criarPainelPedido(article)` (L1303), `ehPaginaProdutoMyp()` (L1378), `extrairIdProdutoUrl(urlStr)` (L1382), `extrairMetaProdutoDoc(doc, fallback = {})` (L1387), `limparRaridadeLivroMyp(raw)` (L1400), `extrairIdiomaCelulaMyp(tdQual, txtFallback)` (L1409), `extrairQualidadeCelulaMyp(tdQual, txtFallback)` (L1429), `extrairPrecoCelulaMyp(tdPreco, txtFallback)` (L1458), `extrairOfertasDeDocumento(doc, meta = {})` (L1473), `normalizarRaridadeJs(raw)` (L1609), `extrairPaginacaoLivroDoc(doc, urlAtual = '')` (L1618), `extrairOfertasPorSecaoDoc(doc)` (L1653), `montarUrlPaginadaLivro(baseUrl, pCert, pOutros)` (L1696), `coletarOfertasComPaginacaoInteligente(urlInicial, meta, raridadesAlvo = [], opts = {})` (L1705), `criarPainelProdutoLivro()` (L1820), `processarFilaCotacaoLivro(file)` (L1912), `extrairDadosColecaoDocumento(doc, urlStr = window.location.href)` (L1999), `sincronizarColecaoBridge(btn)` (L2060), `puxarPendentesEEnviarBridge(btn)` (L2079), `cotarLivroDiretoBridge(btn, colecaoOpts = null)` (L2231), `verificarEExecutarJobAtivo(executar = false)` (L2298), `consultarRastreioPedidoBridge(pedidoId)` (L2387), `criarPainelListaVendas()` (L2427), `inicializar()` (L2498)
### `userscripts/yugipedia_export.user.js` v2.0.0 (314 linhas)
- `limparTexto(str)` (L19), `sanitizarNome(str)` (L23), `escaparCSV(v)` (L32), `obterBridgeUrl()` (L37), `obterBridgeToken()` (L41), `bridgeApi(method, path, payload = null)` (L45), `extrairRaridadesCelula(td)` (L85), `construirGradeTabela(tabela)` (L100), `coletarCartasYugipedia()` (L128), `exportarYugipedia()` (L180), `enviarYugipediaDireto(btn)` (L208), `carregarColecoesYgoBridge()` (L245), `criarBotao()` (L257)
