from pathlib import Path

import database
from services import backup


def _obter_token(client) -> str:
    r = client.get("/api/bridge/config?revelar=1")
    assert r.status_code == 200
    data = r.json()
    assert data["token_configurado"] is True
    assert data["token"]
    return data["token"]


def _headers(token: str) -> dict:
    return {"X-YGO-Bridge-Token": token}


def test_bridge_token_auth_rotacao_e_desativacao(client):
    # Config mascarada não vaza token completo
    r_mask = client.get("/api/bridge/config")
    assert r_mask.status_code == 200
    assert r_mask.json()["token_configurado"] is True
    assert "token" not in r_mask.json()
    assert "..." in r_mask.json()["token_preview"]

    token = _obter_token(client)

    # Ping exige token válido
    assert client.get("/api/bridge/ping").status_code == 401
    assert client.get("/api/bridge/ping", headers=_headers("token_invalido")).status_code == 401

    r_ping = client.get("/api/bridge/ping", headers=_headers(token))
    assert r_ping.status_code == 200
    assert r_ping.json()["ok"] is True
    assert r_ping.json()["versao_ponte"] == "2.1.0"
    assert r_ping.json()["inbox_pendentes"] == 0

    # Desativar ponte -> 503
    r_off = client.put("/api/bridge/config", json={"ativo": False})
    assert r_off.status_code == 200
    assert r_off.json()["ativo"] is False
    assert client.get("/api/bridge/ping", headers=_headers(token)).status_code == 503

    # Reativar e rotacionar token
    assert client.put("/api/bridge/config", json={"ativo": True}).status_code == 200
    r_rot = client.post("/api/bridge/config/rotacionar-token")
    assert r_rot.status_code == 200
    novo_token = r_rot.json()["token"]
    assert novo_token != token
    assert client.get("/api/bridge/ping", headers=_headers(token)).status_code == 401
    assert client.get("/api/bridge/ping", headers=_headers(novo_token)).status_code == 200


def test_bridge_cors_restrito(client):
    for origin_ok in ("https://mypcards.com", "https://www.mypcards.com", "https://yugipedia.com"):
        r = client.options(
            "/api/bridge/ping",
            headers={
                "Origin": origin_ok,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-YGO-Bridge-Token",
            },
        )
        assert r.status_code == 200
        assert r.headers.get("access-control-allow-origin") == origin_ok

    r_evil = client.options(
        "/api/bridge/ping",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-YGO-Bridge-Token",
        },
    )
    assert "access-control-allow-origin" not in r_evil.headers


def test_bridge_backup_pre_mutacao_e_rotacao(tmp_path, monkeypatch):
    db_file = tmp_path / "estoque_teste.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()

    auto_res = backup.garantir_backup_diario(manter=14, db_path=db_file)
    assert auto_res["criado"] is True
    backups_dir = backup.obter_dir_backups(db_file)
    auto_path = backups_dir / auto_res["arquivo"]
    assert auto_path.exists()

    # Cria 4 backups pre_bridge mantendo apenas 2 -> deve manter auto intacto
    for i in range(4):
        res = backup.criar_backup_pre_mutacao(motivo=f"sync_{i}", manter=2, db_path=db_file)
        assert res["criado"] is True
        assert res["tipo"] == "PRE_BRIDGE"
        assert res["arquivo"].startswith(backup.BRIDGE_PREFIX)

    assert auto_path.exists()
    listagem = backup.listar_backups(db_path=db_file)
    pre_bkps = [b for b in listagem if b["tipo"] == "PRE_BRIDGE"]
    auto_bkps = [b for b in listagem if b["tipo"] == "AUTO"]
    assert len(pre_bkps) == 2
    assert len(auto_bkps) == 1

    # DB inexistente não explode
    res_inex = backup.criar_backup_pre_mutacao(motivo="teste", db_path=tmp_path / "nao_existe.db")
    assert res_inex["criado"] is False
    assert res_inex["motivo"] == "db_inexistente"


def test_bridge_inbox_jobs_e_colecoes(client):
    token = _obter_token(client)
    with database.get_conn() as conn:
        from services import bridge as bridge_svc

        inbox_id = bridge_svc.criar_ou_atualizar_inbox(
            conn,
            tipo="PEDIDO_MYP",
            titulo="Pedido MYP #12345",
            payload={"pedido_id": "12345", "itens": []},
            resumo={"pedido_id": "12345", "total_itens": 0},
            referencia_externa="12345",
            substituir_pendente_mesma_ref=True,
        )
        # Reenvio com mesma ref atualiza o registro pendente existente
        inbox_id2 = bridge_svc.criar_ou_atualizar_inbox(
            conn,
            tipo="PEDIDO_MYP",
            titulo="Pedido MYP #12345 (atualizado)",
            payload={"pedido_id": "12345", "itens": [{"x": 1}]},
            resumo={"pedido_id": "12345", "total_itens": 1},
            referencia_externa="12345",
            substituir_pendente_mesma_ref=True,
        )
        assert inbox_id == inbox_id2

    r_list = client.get("/api/bridge/inbox?status=PENDENTE")
    assert r_list.status_code == 200
    assert r_list.json()["pendentes"]["total"] == 1
    assert "payload" not in r_list.json()["itens"][0]

    r_det = client.get(f"/api/bridge/inbox/{inbox_id}")
    assert r_det.status_code == 200
    assert r_det.json()["payload"]["pedido_id"] == "12345"

    r_patch = client.patch(f"/api/bridge/inbox/{inbox_id}", json={"status": "CONSUMIDO"})
    assert r_patch.status_code == 200
    assert r_patch.json()["status"] == "CONSUMIDO"
    assert client.get("/api/bridge/inbox?status=PENDENTE").json()["pendentes"]["total"] == 0

    # Jobs: criar -> consultar -> pausar -> concluir
    r_job = client.post(
        "/api/bridge/jobs",
        json={"tipo": "ATUALIZAR_COTACOES", "modo": "FETCH_LEITURA", "itens": [{"colecao_id": 1}]},
    )
    assert r_job.status_code == 200
    job_id = r_job.json()["id"]

    # Acesso externo sem token deve falhar com 401
    assert client.get("/api/bridge/jobs/ativo", headers={"Origin": "https://mypcards.com"}).status_code == 401
    r_ativo = client.get("/api/bridge/jobs/ativo", headers=_headers(token))
    assert r_ativo.status_code == 200
    assert r_ativo.json()["job"]["id"] == job_id

    r_upd = client.patch(
        f"/api/bridge/jobs/{job_id}",
        headers=_headers(token),
        json={"status": "CONCLUIDO", "indice_atual": 1, "resultado_append": {"ok": True}},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["status"] == "CONCLUIDO"
    assert len(r_upd.json()["resultados"]) == 1
    assert client.get("/api/bridge/jobs/ativo").json()["job"] is None

    # Coleções via ponte
    r_cols = client.get("/api/bridge/colecoes", headers=_headers(token))
    assert r_cols.status_code == 200
    assert isinstance(r_cols.json()["colecoes"], list)


def test_bridge_myp_sync_pendentes_confirmar_e_livro(client):
    token = _obter_token(client)
    hdr = _headers(token)

    # 1. Sincronizar coleção nova via ponte
    r_sync = client.post(
        "/api/bridge/myp/sincronizar-colecao",
        headers=hdr,
        json={
            "nome_slug": "Test_Bridge_Set",
            "nome_exibicao": "Test Bridge Set",
            "myp_idedicao": "999",
            "myp_idmarca": "1",
            "myp_url": "https://mypcards.com/yugioh/cadastro/multiplo?idedicao=999&idmarca=1",
            "opcoes": {
                "idiomas": ["Português", "Inglês"],
                "qualidades": ["NM", "SP"],
                "raridades": ["Common", "Ultra Rare"],
                "status": ["Ativo"],
            },
            "catalogo": [
                {
                    "idproduto": "10001",
                    "codigo": "TBS-EN001",
                    "nome": "Dragão Teste",
                    "qtd_mercado": 12,
                    "min_preco": "10,00",
                    "med_preco": "15,00",
                    "idioma": "Inglês",
                    "qualidade": "NM",
                    "raridade": "Ultra Rare",
                    "status": "Ativo",
                }
            ],
        },
    )
    assert r_sync.status_code == 200
    s1 = r_sync.json()
    col_id = s1["colecao_id"]
    assert s1["novas_cartas"] == 1
    assert s1["opcoes_atualizadas"] is True
    assert s1["diff_divergentes"] == 0
    assert s1["inbox_id"] is None

    # Confere metadados MYP salvos na coleção
    r_col_list = client.get("/api/bridge/colecoes", headers=hdr)
    col_info = next(c for c in r_col_list.json()["colecoes"] if c["id"] == col_id)
    assert col_info["myp_idedicao"] == "999"
    assert "idedicao=999" in col_info["myp_url"]

    # Atualiza item local com qtd=2, preço=25,00 e marca como pendente
    itens_res = client.get(f"/api/colecoes/{col_id}/itens").json()
    item_id = itens_res["itens"][0]["id"]
    cat_id = itens_res["itens"][0]["catalogo_id"]
    r_upd = client.patch(f"/api/estoque/{item_id}", json={"quantidade": 2, "preco_venda_centavos": 2500})
    assert r_upd.status_code == 200
    assert r_upd.json()["sincronizado_myp"] == 0

    # 2. Re-sync atualiza cotação sem sobrescrever qtd/preço local e gera ESTOQUE_DIFF na inbox
    r_sync2 = client.post(
        "/api/bridge/myp/sincronizar-colecao",
        headers=hdr,
        json={
            "nome_slug": "Test_Bridge_Set",
            "myp_idedicao": "999",
            "catalogo": [
                {
                    "idproduto": "10001",
                    "codigo": "TBS-EN001",
                    "nome": "Dragão Teste",
                    "qtd_mercado": 20,
                    "min_preco": "12,00",
                    "med_preco": "18,00",
                }
            ],
            "estoque_cadastrado": [
                {
                    "idestoque": "EST-100",
                    "idproduto": "10001",
                    "codigo": "TBS-EN001",
                    "nome": "Dragão Teste",
                    "idioma": "Inglês",
                    "qualidade": "NM",
                    "raridade": "Ultra Rare",
                    "status": "Ativo",
                    "quantidade_cadastrada": "1",
                    "preco_cadastrado": "22,00",
                }
            ],
        },
    )
    assert r_sync2.status_code == 200
    s2 = r_sync2.json()
    assert s2["cotacoes_atualizadas"] == 1
    assert s2["diff_divergentes"] >= 1
    assert s2["inbox_id"] is not None

    # Preço e quantidade locais permanecem intactos
    it_apos = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert it_apos["quantidade"] == 2
    assert it_apos["preco_venda_centavos"] == 2500
    assert it_apos["min_preco_centavos"] == 1200

    # 3. Cria 2ª variante com MESMO preço -> pendentes deve bloquear com 400
    r_var = client.post(
        "/api/estoque",
        json={
            "catalogo_id": cat_id,
            "idioma": "Inglês",
            "qualidade": "NM",
            "raridade": "Ultra Rare",
            "status": "Ativo",
            "quantidade": 1,
            "preco_venda_centavos": 2500,
        },
    )
    assert r_var.status_code == 200
    item_id_2 = r_var.json()["id"]

    r_pend_colisao = client.get("/api/bridge/myp/pendentes?myp_idedicao=999", headers=hdr)
    assert r_pend_colisao.status_code == 400

    # Desempata preço da 2ª variante -> 1ª ATUALIZAR, 2ª CRIAR
    r_upd2 = client.patch(f"/api/estoque/{item_id_2}", json={"preco_venda_centavos": 2501})
    assert r_upd2.status_code == 200
    r_pend = client.get("/api/bridge/myp/pendentes?myp_idedicao=999", headers=hdr)
    assert r_pend.status_code == 200
    p_data = r_pend.json()
    assert p_data["total"] == 2
    acoes = {it["item_id_local"]: it["acao"] for it in p_data["itens"]}
    assert acoes[item_id] == "ATUALIZAR"
    assert acoes[item_id_2] == "CRIAR"

    # 4. Confirmar item linha a linha + proteção CONFLITO_ID_ESTOQUE
    r_conf1 = client.post(
        "/api/bridge/myp/confirmar-item",
        headers=hdr,
        json={
            "colecao_id": col_id,
            "item_id_local": item_id,
            "idestoque_final": "EST-901",
            "idproduto": "10001",
            "codigo": "TBS-EN001",
            "nome": "Dragão Teste",
            "idioma": "Inglês",
            "qualidade": "NM",
            "raridade": "Ultra Rare",
            "status": "Ativo",
            "quantidade": 2,
            "preco": "25,00",
            "acao": "ATUALIZAR",
            "sync_resultado": "OK",
        },
    )
    assert r_conf1.status_code == 200
    assert r_conf1.json()["ok"] is True
    assert r_conf1.json()["idestoque_final"] == "EST-901"

    r_conf2_conflito = client.post(
        "/api/bridge/myp/confirmar-item",
        headers=hdr,
        json={
            "colecao_id": col_id,
            "item_id_local": item_id_2,
            "idestoque_final": "EST-901",
            "idproduto": "10001",
            "codigo": "TBS-EN001",
            "nome": "Dragão Teste",
            "idioma": "Inglês",
            "qualidade": "NM",
            "raridade": "Ultra Rare",
            "status": "Ativo",
            "quantidade": 1,
            "preco": "25,01",
            "acao": "CRIAR",
            "sync_resultado": "OK",
        },
    )
    assert r_conf2_conflito.status_code == 200
    assert r_conf2_conflito.json()["ok"] is False
    assert r_conf2_conflito.json()["resultado_final"] == "CONFLITO_ID_ESTOQUE"

    # 5. Finalizar sync grava em sync_logs
    r_fin = client.post(
        "/api/bridge/myp/finalizar-sync",
        headers=hdr,
        json={
            "colecao_id": col_id,
            "colecao_slug": "Test_Bridge_Set",
            "detalhes": [
                {"item_id_local": item_id, "resultado": "OK"},
                {"item_id_local": item_id_2, "resultado": "CONFLITO_ID_ESTOQUE"},
            ],
        },
    )
    assert r_fin.status_code == 200
    assert r_fin.json()["total_ok"] == 1
    assert r_fin.json()["total_falhas"] == 1
    logs = client.get("/api/sync-logs").json()
    assert any(l["id"] == r_fin.json()["sync_log_id"] for l in logs)

    # 6. Fila de cotação e livro de ofertas via ponte
    r_fila = client.get("/api/bridge/myp/fila-cotacao?myp_idedicao=999", headers=hdr)
    assert r_fila.status_code == 200
    assert r_fila.json()["total"] == 1

    r_livro = client.post(
        "/api/bridge/myp/livro-ofertas",
        headers=hdr,
        json={
            "myp_idedicao": "999",
            "registros": [
                {
                    "idproduto": "10001",
                    "codigo": "TBS-EN001",
                    "nome": "Dragão Teste",
                    "ofertas": [
                        {
                            "raridade": "Ultra Rare",
                            "qualidade": "NM",
                            "idioma": "Inglês",
                            "quantidade": 2,
                            "preco_centavos": 1800,
                            "vendedor": "LojaAlpha",
                        }
                    ],
                }
            ],
        },
    )
    assert r_livro.status_code == 200
    assert r_livro.json()["ofertas_validas"] == 1
    assert r_livro.json()["cartas_atualizadas"] == 1


def test_bridge_yugipedia_pedidos_status_e_rastreio(client):
    token = _obter_token(client)
    hdr = _headers(token)

    # Prepara coleção e estoque para testar Yugipedia + Pedido
    r_sync = client.post(
        "/api/bridge/myp/sincronizar-colecao",
        headers=hdr,
        json={
            "nome_slug": "MP24_Test",
            "nome_exibicao": "Mega Tin 2024",
            "myp_idedicao": "2401",
            "opcoes": {"raridades": ["Common", "Ultra Rare", "Prismatic Secret Rare"]},
            "catalogo": [
                {
                    "idproduto": "20001",
                    "codigo": "MP24-EN001",
                    "nome": "Blue-Eyes Teste",
                    "min_preco": "10,00",
                    "med_preco": "15,00",
                    "idioma": "Inglês",
                    "qualidade": "NM",
                    "raridade": "Ultra Rare",
                    "status": "Ativo",
                }
            ],
        },
    )
    assert r_sync.status_code == 200
    col_id = r_sync.json()["colecao_id"]
    item_id = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]["id"]
    assert client.patch(f"/api/estoque/{item_id}", json={"quantidade": 3, "preco_venda_centavos": 1500}).status_code == 200

    # 1. Yugipedia com auto-detecção por prefixo/código
    r_yugi_auto = client.post(
        "/api/bridge/yugipedia",
        headers=hdr,
        json={
            "nome_set": "25th Anniversary Tin",
            "yugipedia_url": "https://yugipedia.com/wiki/Set_Card_Lists:MP24_Test",
            "registros": [
                {"yugipedia_card_number": "MP24-EN001", "name": "Blue-Eyes Teste", "rarities": "Ultra Rare|Prismatic Secret Rare"}
            ],
        },
    )
    assert r_yugi_auto.status_code == 200
    assert r_yugi_auto.json()["resolvido"] is True
    assert r_yugi_auto.json()["colecao_id"] == col_id
    assert r_yugi_auto.json()["inbox_id"] is not None

    # 2. Yugipedia sem match -> inbox pendente de vínculo + vincular-colecao
    r_yugi_pend = client.post(
        "/api/bridge/yugipedia",
        headers=hdr,
        json={
            "nome_set": "Set Misterioso",
            "yugipedia_url": "https://yugipedia.com/wiki/Set_Card_Lists:Outro",
            "registros": [
                {"yugipedia_card_number": "XYZ-EN099", "name": "Carta X", "rarities": "Common"}
            ],
        },
    )
    assert r_yugi_pend.status_code == 200
    assert r_yugi_pend.json()["resolvido"] is False
    pend_inbox_id = r_yugi_pend.json()["inbox_id"]

    r_vinc = client.post(f"/api/bridge/inbox/{pend_inbox_id}/vincular-colecao", json={"colecao_id": col_id})
    assert r_vinc.status_code == 200
    assert r_vinc.json()["colecao_id"] == col_id
    assert "preview" in r_vinc.json()

    # 3. Pedido MYP novo vai para inbox SEM baixar estoque
    pedido_payload = {
        "schema": "controle_ygo_pedido_myp_v1",
        "pedido_id": "555001",
        "data": "2026-12-21",
        "status_pagamento": "PENDENTE",
        "comprador": {"nome": "Fulano Teste", "apelido_myp": "fulanoygo"},
        "rastreio": {"codigo_rastreio": "", "transportadora": ""},
        "valores": {"subtotal_centavos": 1500, "frete_recebido_centavos": 1000, "taxa_myp_centavos": 165, "taxa_pct": 11.0, "liquido_myp_centavos": 2335},
        "itens": [
            {
                "idestoque_myp": "",
                "idproduto": "20001",
                "codigo": "MP24-EN001",
                "nome": "Blue-Eyes Teste",
                "idioma": "Inglês",
                "raridade": "Ultra Rare",
                "qualidade": "NM",
                "quantidade": 1,
                "preco_unitario_centavos": 1500,
                "total_centavos": 1500,
            }
        ],
    }
    r_ped = client.post("/api/bridge/myp/pedido", headers=hdr, json=pedido_payload)
    assert r_ped.status_code == 200
    assert r_ped.json()["acao"] == "INBOX_CRIADA"
    assert client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]["quantidade"] == 3

    # Conferência de status antes de lançar venda -> NA_INBOX e NOVO_NO_MYP
    r_st1 = client.post(
        "/api/bridge/myp/pedidos-status",
        headers=hdr,
        json={
            "pedidos": [
                {"pedido_id": "555001", "status_myp": "Aguardando pagamento", "status_pagamento": "PENDENTE", "valor_centavos": 1500},
                {"pedido_id": "555999", "status_myp": "Pago", "status_pagamento": "PAGO", "valor_centavos": 2000},
            ]
        },
    )
    assert r_st1.status_code == 200
    mapa_st1 = {it["pedido_id"]: it["situacao"] for it in r_st1.json()["itens"]}
    assert mapa_st1["555001"] == "NA_INBOX"
    assert mapa_st1["555999"] == "NOVO_NO_MYP"

    # Cria venda real vinculada ao Pedido MYP #555001 (PENDENTE, sem rastreio)
    r_venda = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-21",
            "canal": "MYP",
            "comprador": "Fulano Teste",
            "status_pagamento": "PENDENTE",
            "forma_pagamento": "SALDO_MYP",
            "observacao": "Pedido MYP #555001",
            "itens": [{"estoque_item_id": item_id, "quantidade": 1, "preco_unitario_centavos": 1500}],
        },
    )
    assert r_venda.status_code == 200
    venda_id = r_venda.json()["id"]

    # Status divergente (local PENDENTE, MYP PAGO)
    r_st_div = client.post(
        "/api/bridge/myp/pedidos-status",
        headers=hdr,
        json={"pedidos": [{"pedido_id": "555001", "status_myp": "Pago", "status_pagamento": "PAGO"}]},
    )
    assert r_st_div.json()["itens"][0]["situacao"] == "STATUS_PGTO_DIVERGENTE"

    # Reenviar pedido existente como PAGO + rastreio atualiza venda sem duplicar
    pedido_payload["status_pagamento"] = "PAGO"
    pedido_payload["rastreio"] = {"codigo_rastreio": "BR123456789XX", "transportadora": "Correios"}
    r_ped2 = client.post("/api/bridge/myp/pedido", headers=hdr, json=pedido_payload)
    assert r_ped2.status_code == 200
    assert r_ped2.json()["acao"] == "VENDA_ATUALIZADA"
    assert r_ped2.json()["venda_id"] == venda_id
    assert "status_pagamento" in r_ped2.json()["campos_atualizados"]
    assert "codigo_rastreio" in r_ped2.json()["campos_atualizados"]

    # Conferência de status: AGUARDANDO_ENVIO_COM_RASTREIO vs SINCRONIZADO
    r_st2 = client.post(
        "/api/bridge/myp/pedidos-status",
        headers=hdr,
        json={"pedidos": [{"pedido_id": "555001", "status_myp": "Pago", "status_pagamento": "PAGO"}]},
    )
    assert r_st2.json()["itens"][0]["situacao"] == "AGUARDANDO_ENVIO_COM_RASTREIO"
    r_st3 = client.post(
        "/api/bridge/myp/pedidos-status",
        headers=hdr,
        json={"pedidos": [{"pedido_id": "555001", "status_myp": "Enviado", "status_pagamento": "PAGO"}]},
    )
    assert r_st3.json()["itens"][0]["situacao"] == "SINCRONIZADO"

    # 4. Retorno de rastreio app -> MYP
    r_ras_ok = client.get("/api/bridge/myp/pedido/555001/rastreio", headers=hdr)
    assert r_ras_ok.status_code == 200
    assert r_ras_ok.json()["encontrado"] is True
    assert r_ras_ok.json()["codigo_rastreio"] == "BR123456789XX"
    assert r_ras_ok.json()["transportadora"] == "Correios"
    assert "rastreio" in r_ras_ok.json()["mensagem_padrao"].lower()

    r_ras_no = client.get("/api/bridge/myp/pedido/000000/rastreio", headers=hdr)
    assert r_ras_no.status_code == 200
    assert r_ras_no.json()["encontrado"] is False


def test_bridge_userscripts_contratos_e_invariante_offline(client):
    import re

    root = Path(__file__).resolve().parent.parent
    myp_src = (root / "userscripts" / "myp_assistido.user.js").read_text(encoding="utf-8")
    yugi_src = (root / "userscripts" / "yugipedia_export.user.js").read_text(encoding="utf-8")

    # MYP v2.1.0
    assert re.search(r"@version\s+2\.1\.0", myp_src)
    assert re.search(r"@grant\s+GM_xmlhttpRequest", myp_src)
    assert re.search(r"@connect\s+127\.0\.0\.1", myp_src)
    assert "X-YGO-Bridge-Token" in myp_src
    for endpoint in (
        "/api/bridge/myp/sincronizar-colecao",
        "/api/bridge/myp/pendentes",
        "/api/bridge/myp/confirmar-item",
        "/api/bridge/myp/pedido",
        "/api/bridge/myp/pedidos-status",
        "/api/bridge/myp/livro-ofertas",
    ):
        assert endpoint in myp_src, f"Endpoint ausente no MYP userscript: {endpoint}"
    assert "cf-challenge" in myp_src
    assert "429" in myp_src

    # Rastreio não pode disparar submit automático
    idx_ras = myp_src.index("async function consultarRastreioPedidoBridge")
    bloco_ras = myp_src[idx_ras : idx_ras + 2600]
    assert ".submit(" not in bloco_ras

    # Yugipedia v2.0.0
    assert re.search(r"@version\s+2\.0\.0", yugi_src)
    assert re.search(r"@grant\s+GM_xmlhttpRequest", yugi_src)
    assert re.search(r"@connect\s+127\.0\.0\.1", yugi_src)
    assert "/api/bridge/yugipedia" in yugi_src

    # Invariante offline estrito nos ativos web do app
    for rota in ("/", "/static/styles.css", "/static/js/estoque_grid.js", "/static/js/bridge.js"):
        resp = client.get(rota)
        assert resp.status_code == 200
        assert "http://" not in resp.text and "https://" not in resp.text
