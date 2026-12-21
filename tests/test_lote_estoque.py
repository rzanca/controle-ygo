import database


def _upload_csv(client, filename: str, content: str):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": "", "colecao_slug_manual": ""},
    )


def _criar_item_catalogo(client, qtd: int = 0, preco: str = ""):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        f"5001;yugioh_wisu-en010;Stake Your Soul!;10;12,00;18,00;PT;NM - Quase nova;Ultra Rara;Vender;{qtd if qtd > 0 else ''};{preco}",
    ])
    res = _upload_csv(client, "mypcards_WISU_2026-12-15.csv", cat_csv)
    assert res.status_code == 200
    col_id = res.json()["colecao_id"]
    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    return col_id, itens[0]


def test_patch_entrada_zero_para_n_com_preset_completo(client):
    _, item = _criar_item_catalogo(client, qtd=0, preco="")
    assert item["quantidade"] == 0
    assert item["sincronizado_myp"] == 1

    resp = client.patch(
        f"/api/estoque/{item['id']}",
        json={
            "quantidade": 3,
            "idioma": "EN",
            "qualidade": "SP - Pouco jogada",
            "status": "Exibir",
            "observacao": "CX-WISU",
            "preco_venda_centavos": 1200,
        },
    )
    assert resp.status_code == 200
    upd = resp.json()
    assert upd["quantidade"] == 3
    assert upd["idioma"] == "EN"
    assert upd["qualidade"] == "SP - Pouco jogada"
    assert upd["status"] == "Exibir"
    assert upd["observacao"] == "CX-WISU"
    assert upd["preco_venda_centavos"] == 1200
    assert upd["sincronizado_myp"] == 0


def test_patch_incremento_com_estoque_existente_preserva_atributos(client):
    col_id, item = _criar_item_catalogo(client)
    setup = client.patch(
        f"/api/estoque/{item['id']}",
        json={"quantidade": 1, "preco_venda_centavos": 2500, "observacao": "P1", "idioma": "EN"},
    )
    assert setup.status_code == 200

    resp = client.patch(f"/api/estoque/{item['id']}", json={"quantidade": 2})
    assert resp.status_code == 200
    upd = resp.json()
    assert upd["quantidade"] == 2
    assert upd["idioma"] == "EN"
    assert upd["observacao"] == "P1"
    assert upd["preco_venda_centavos"] == 2500

    recarregado = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert recarregado["quantidade"] == 2
    assert recarregado["idioma"] == "EN"
    assert recarregado["observacao"] == "P1"
    assert recarregado["preco_venda_centavos"] == 2500


def test_patch_somente_observacao_mantem_sync_myp_intacto(client):
    _, item = _criar_item_catalogo(client, qtd=2, preco="15,00")
    assert item["sincronizado_myp"] == 1

    resp = client.patch(f"/api/estoque/{item['id']}", json={"observacao": "FOIL | topo"})
    assert resp.status_code == 200
    upd = resp.json()
    assert upd["observacao"] == "FOIL | topo"
    assert upd["sincronizado_myp"] == 1


def test_ativos_preset_offline(client):
    resp = client.get("/static/js/estoque_preset.js")
    assert resp.status_code == 200
    assert "http://" not in resp.text
    assert "https://" not in resp.text


def test_ativos_filtros_offline_e_contrato_global_pastas(client):
    resp_js = client.get("/static/js/estoque_filtros.js")
    assert resp_js.status_code == 200
    assert "http://" not in resp_js.text
    assert "https://" not in resp_js.text

    _, item = _criar_item_catalogo(client)
    client.patch(f"/api/estoque/{item['id']}", json={"quantidade": 2, "preco_venda_centavos": 2500, "observacao": "Pasta A"})

    resp_pastas = client.get("/api/estoque/pastas")
    assert resp_pastas.status_code == 200
    pastas = resp_pastas.json()
    assert isinstance(pastas, list)
    assert all(isinstance(p, str) for p in pastas)
    assert "Pasta A" in pastas

    resp_global = client.get("/api/estoque/global")
    assert resp_global.status_code == 200
    itens = resp_global.json()["itens"]
    assert len(itens) >= 1
    campos_obrigatorios = {
        "observacao", "raridade", "idioma", "qualidade", "status",
        "preco_venda_centavos", "sincronizado_myp", "ja_no_myp",
        "qtd_reservada", "qtd_mercado",
    }
    assert campos_obrigatorios.issubset(set(itens[0].keys()))


def _criar_lote_itens(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "5001;yugioh_wisu-en010;Stake Your Soul!;10;12,00;18,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "5002;yugioh_wisu-en011;Razen;5;0,30;0,80;PT;NM - Quase nova;Super Rara;Exibir;;",
        "5003;yugioh_wisu-en012;Borger;0;;;PT;NM - Quase nova;Rara;Exibir;;",
    ])
    res = _upload_csv(client, "mypcards_WISU_2026-12-15.csv", cat_csv)
    assert res.status_code == 200
    col_id = res.json()["colecao_id"]
    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]

    client.patch(f"/api/estoque/{itens[0]['id']}", json={"quantidade": 2, "preco_venda_centavos": 1500, "status": "Vender"})
    client.patch(f"/api/estoque/{itens[1]['id']}", json={"quantidade": 1, "preco_venda_centavos": 100, "status": "Exibir"})
    client.patch(f"/api/estoque/{itens[2]['id']}", json={"quantidade": 3, "preco_venda_centavos": 500, "status": "Exibir"})
    client.post(f"/api/colecoes/{col_id}/marcar-sincronizado")

    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    return col_id, itens


def test_lote_dry_run_nao_persiste_e_reporta_sync(client):
    col_id, itens = _criar_lote_itens(client)
    ids = [it["id"] for it in itens]

    resp = client.post(
        "/api/estoque/lote/preview",
        json={"itens_ids": ids, "status": "Vender"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_selecionados"] == 3
    assert data["total_afetados"] == 2
    assert data["total_sem_mudanca"] == 1
    assert data["ficarao_pendentes_myp"] == 2
    assert data["mantem_sync_myp"] == 0
    assert len(data["amostra"]) == 2

    recarregado = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    assert all(it["sincronizado_myp"] == 1 for it in recarregado)
    assert recarregado[1]["status"] == "Exibir"
    assert client.get("/api/estoque/lote/ultimo-undo").json()["disponivel"] is False


def test_lote_apenas_observacao_preserva_sync_myp(client):
    col_id, itens = _criar_lote_itens(client)
    ids = [it["id"] for it in itens]

    r1 = client.post(
        "/api/estoque/lote/aplicar",
        json={"itens_ids": ids, "modo_observacao": "substituir", "observacao": "CX-WISU"},
    )
    assert r1.status_code == 200
    assert r1.json()["ficarao_pendentes_myp"] == 0
    assert r1.json()["mantem_sync_myp"] == 3

    r2 = client.post(
        "/api/estoque/lote/aplicar",
        json={"itens_ids": [ids[0]], "modo_observacao": "anexar", "observacao": "topo"},
    )
    assert r2.status_code == 200
    it0 = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert it0["observacao"] == "CX-WISU | topo"
    assert it0["sincronizado_myp"] == 1

    r3 = client.post(
        "/api/estoque/lote/aplicar",
        json={"itens_ids": [ids[0]], "modo_observacao": "limpar"},
    )
    assert r3.status_code == 200
    it0_limpo = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert it0_limpo["observacao"] == ""
    assert it0_limpo["sincronizado_myp"] == 1


def test_lote_campo_comercial_marca_pendente_apenas_nos_alterados(client):
    col_id, itens = _criar_lote_itens(client)
    ids = [it["id"] for it in itens]

    resp = client.post(
        "/api/estoque/lote/aplicar",
        json={"itens_ids": ids, "status": "Vender"},
    )
    assert resp.status_code == 200
    assert resp.json()["total_afetados"] == 2
    assert resp.json()["ficarao_pendentes_myp"] == 2

    depois = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    assert depois[0]["sincronizado_myp"] == 1  # já era "Vender"
    assert depois[1]["sincronizado_myp"] == 0  # era "Exibir"
    assert depois[2]["sincronizado_myp"] == 0  # era "Exibir"


def test_lote_reprecificacao_decimal_piso_e_sem_referencia(client):
    col_id, itens = _criar_lote_itens(client)
    ids = [it["id"] for it in itens]

    # Rejeita float em *_centavos
    bad = client.post(
        "/api/estoque/lote/preview",
        json={"itens_ids": ids, "reprecificar": {"modo": "fixo_centavos", "valor_centavos": 120.5}},
    )
    assert bad.status_code == 422

    # base_min com +5% e arredondamento 10 centavos:
    # item 0: 1200 * 1.05 = 1260
    # item 1: 30 * 1.05 = 31.5 -> 32 -> arred 30 -> piso 50
    # item 2: sem min_preco_centavos -> mantém 500
    resp = client.post(
        "/api/estoque/lote/aplicar",
        json={
            "itens_ids": ids,
            "reprecificar": {
                "modo": "base_min",
                "percentual": 5.0,
                "piso_centavos": 50,
                "arredondamento_centavos": 10,
            },
        },
    )
    assert resp.status_code == 200
    depois = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    assert depois[0]["preco_venda_centavos"] == 1260
    assert depois[0]["sincronizado_myp"] == 0
    assert depois[1]["preco_venda_centavos"] == 50
    assert depois[1]["sincronizado_myp"] == 0
    assert depois[2]["preco_venda_centavos"] == 500
    assert depois[2]["sincronizado_myp"] == 1


def test_lote_undo_restaura_estado_e_sync_original(client):
    col_id, itens = _criar_lote_itens(client)
    ids = [it["id"] for it in itens]

    apl = client.post(
        "/api/estoque/lote/aplicar",
        json={"itens_ids": ids, "qualidade": "SP - Pouco jogada", "quantidade_modo": "somar", "quantidade_valor": 2},
    )
    assert apl.status_code == 200
    token = apl.json()["undo_token"]
    assert token

    undo1 = client.post("/api/estoque/lote/desfazer", json={"token": token})
    assert undo1.status_code == 200
    assert undo1.json()["restaurados"] == 3

    depois = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    assert depois[0]["qualidade"] == "NM - Quase nova"
    assert depois[0]["quantidade"] == 2
    assert depois[0]["sincronizado_myp"] == 1

    undo2 = client.post("/api/estoque/lote/desfazer", json={"token": token})
    assert undo2.status_code == 404


def test_lote_undo_conflito_409_e_override(client):
    col_id, itens = _criar_lote_itens(client)
    ids = [it["id"] for it in itens]

    apl = client.post(
        "/api/estoque/lote/aplicar",
        json={"itens_ids": ids, "observacao": "P1", "modo_observacao": "substituir"},
    )
    token = apl.json()["undo_token"]

    # Edita manualmente o item 0 após o lote
    ed = client.patch(f"/api/estoque/{ids[0]}", json={"observacao": "MANUAL"})
    assert ed.status_code == 200

    conf = client.post("/api/estoque/lote/desfazer", json={"token": token, "ignorar_conflitos": False})
    assert conf.status_code == 409
    assert len(conf.json()["conflitos"]) == 1
    assert conf.json()["conflitos"][0]["id"] == ids[0]

    # Edição manual preservada
    it0 = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert it0["observacao"] == "MANUAL"

    # Override com ignorar_conflitos=True
    forcado = client.post("/api/estoque/lote/desfazer", json={"token": token, "ignorar_conflitos": True})
    assert forcado.status_code == 200
    assert forcado.json()["restaurados"] == 3
    it0_rest = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert it0_rest["observacao"] == ""


def test_ativos_lote_offline(client):
    resp = client.get("/static/js/estoque_lote.js")
    assert resp.status_code == 200
    assert "http://" not in resp.text
    assert "https://" not in resp.text


def _criar_cartas_classificador(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "6001;yugioh_wisu-en001;Carta Collector;5;40,00;50,00;PT;NM - Quase nova;Collector's Rare;Vender;;",
        "6002;yugioh_wisu-en002;Carta Quarter;3;25,00;30,00;PT;NM - Quase nova;Quarter Century Secret Rare;Vender;;",
        "6003;yugioh_wisu-en003;Carta Super Cara;8;30,00;35,00;PT;NM - Quase nova;Super Rara;Vender;;",
        "6004;yugioh_wisu-en004;Carta Rara Media;10;6,00;8,00;PT;NM - Quase nova;Rara;Vender;;",
        "6005;yugioh_wisu-en005;Carta Comum Bulk;20;1,00;1,50;PT;NM - Quase nova;Comum;Vender;;",
    ])
    res = _upload_csv(client, "mypcards_WISU_2026-12-16.csv", cat_csv)
    assert res.status_code == 200
    col_id = res.json()["colecao_id"]
    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    por_cod = {it["codigo"]: it for it in itens}

    client.patch(f"/api/estoque/{por_cod['yugioh_wisu-en001']['id']}", json={"quantidade": 1, "preco_venda_centavos": 5000})
    client.patch(f"/api/estoque/{por_cod['yugioh_wisu-en002']['id']}", json={"quantidade": 1, "preco_venda_centavos": 3000})
    client.patch(f"/api/estoque/{por_cod['yugioh_wisu-en003']['id']}", json={"quantidade": 1, "preco_venda_centavos": 3500})
    client.patch(f"/api/estoque/{por_cod['yugioh_wisu-en004']['id']}", json={"quantidade": 2, "preco_venda_centavos": 800})
    client.patch(f"/api/estoque/{por_cod['yugioh_wisu-en005']['id']}", json={"quantidade": 4, "preco_venda_centavos": 150})
    client.post(f"/api/colecoes/{col_id}/marcar-sincronizado")

    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    return col_id, {it["codigo"]: it for it in itens}


def test_classificador_regras_default_e_persistencia(client):
    resp_get = client.get("/api/estoque/classificador/regras")
    assert resp_get.status_code == 200
    dados = resp_get.json()
    assert len(dados["regras"]) == 4
    assert [r["id"] for r in dados["regras"]] == ["foil", "alto_valor", "bulk", "colecao"]

    regras_editadas = dados["regras"]
    for r in regras_editadas:
        if r["id"] == "alto_valor":
            r["preco_min_centavos"] = 3500
            r["destino"] = "P1-TOP"

    resp_put = client.put("/api/estoque/classificador/regras", json={"regras": regras_editadas})
    assert resp_put.status_code == 200

    resp_get2 = client.get("/api/estoque/classificador/regras")
    assert resp_get2.status_code == 200
    alto = next(r for r in resp_get2.json()["regras"] if r["id"] == "alto_valor")
    assert alto["preco_min_centavos"] == 3500
    assert alto["destino"] == "P1-TOP"


def test_classificador_prioridade_first_match_e_set(client):
    col_id, _ = _criar_cartas_classificador(client)
    resp = client.post(
        "/api/estoque/classificador/simular",
        json={"colecao_id": col_id, "apenas_sem_pasta": True, "apenas_em_estoque": True},
    )
    assert resp.status_code == 200
    sim = resp.json()
    assert sim["total_analisados"] == 5
    assert sim["total_sugestoes"] == 5
    assert sim["ficarao_pendentes_myp"] == 0

    por_cod = {s["codigo"]: s["pasta_sugerida"] for s in sim["sugestoes"]}
    assert por_cod["yugioh_wisu-en001"] == "FOIL"
    assert por_cod["yugioh_wisu-en002"] == "FOIL"
    assert por_cod["yugioh_wisu-en003"] == "P1"
    assert por_cod["yugioh_wisu-en004"] == "CX-WISU"
    assert por_cod["yugioh_wisu-en005"] == "BLK"


def test_classificador_apenas_sem_pasta_protege_organizadas(client):
    col_id, por_cod = _criar_cartas_classificador(client)
    id_super = por_cod["yugioh_wisu-en003"]["id"]
    client.patch(f"/api/estoque/{id_super}", json={"observacao": "P2"})

    sim_sem = client.post(
        "/api/estoque/classificador/simular",
        json={"colecao_id": col_id, "apenas_sem_pasta": True, "apenas_em_estoque": True},
    ).json()
    assert all(s["estoque_item_id"] != id_super for s in sim_sem["sugestoes"])

    sim_todas = client.post(
        "/api/estoque/classificador/simular",
        json={"colecao_id": col_id, "apenas_sem_pasta": False, "apenas_em_estoque": True},
    ).json()
    match_super = [s for s in sim_todas["sugestoes"] if s["estoque_item_id"] == id_super]
    assert len(match_super) == 1
    assert match_super[0]["pasta_sugerida"] == "P1"


def test_classificador_aplicar_preserva_sync_myp_e_suporta_undo(client):
    col_id, por_cod = _criar_cartas_classificador(client)
    itens_aplicar = [
        {"estoque_item_id": por_cod["yugioh_wisu-en001"]["id"], "pasta": "FOIL"},
        {"estoque_item_id": por_cod["yugioh_wisu-en003"]["id"], "pasta": "P1"},
        {"estoque_item_id": por_cod["yugioh_wisu-en004"]["id"], "pasta": "CX-WISU"},
    ]
    resp = client.post("/api/estoque/classificador/aplicar", json={"itens": itens_aplicar})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_afetados"] == 3
    assert data["ficarao_pendentes_myp"] == 0
    assert data["mantem_sync_myp"] == 3
    token = data["undo_token"]
    assert token

    apos = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    assert apos["yugioh_wisu-en001"]["observacao"] == "FOIL"
    assert apos["yugioh_wisu-en003"]["observacao"] == "P1"
    assert apos["yugioh_wisu-en004"]["observacao"] == "CX-WISU"
    assert all(it["sincronizado_myp"] == 1 for it in apos.values())

    undo = client.post("/api/estoque/lote/desfazer", json={"token": token})
    assert undo.status_code == 200
    assert undo.json()["restaurados"] == 3

    restaurado = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    assert restaurado["yugioh_wisu-en001"]["observacao"] == ""
    assert restaurado["yugioh_wisu-en003"]["observacao"] == ""
    assert restaurado["yugioh_wisu-en004"]["observacao"] == ""
    assert all(it["sincronizado_myp"] == 1 for it in restaurado.values())


def _ler_entrada_e_sync_db(ids: list[int]) -> dict[int, tuple[str, int]]:
    placeholders = ",".join("?" for _ in ids)
    with database.get_conn() as conn:
        rows = conn.execute(
            f"SELECT id, COALESCE(entrada_estoque_em, '') AS entrada_estoque_em, sincronizado_myp FROM estoque_itens WHERE id IN ({placeholders})",
            ids,
        ).fetchall()
    return {r["id"]: (r["entrada_estoque_em"], r["sincronizado_myp"]) for r in rows}


def test_lote_entrada_estoque_em_preserva_sync_myp_e_suporta_undo(client):
    col_id, itens = _criar_lote_itens(client)
    ids = [it["id"] for it in itens]
    estado_original = _ler_entrada_e_sync_db(ids)

    prev = client.post(
        "/api/estoque/lote/preview",
        json={"itens_ids": ids, "entrada_estoque_em": "2024-06-15"},
    )
    assert prev.status_code == 200
    prev_data = prev.json()
    assert prev_data["total_afetados"] == 3
    assert prev_data["ficarao_pendentes_myp"] == 0
    assert prev_data["mantem_sync_myp"] == 3

    assert _ler_entrada_e_sync_db(ids) == estado_original

    apl = client.post(
        "/api/estoque/lote/aplicar",
        json={"itens_ids": ids, "entrada_estoque_em": "2024-06-15"},
    )
    assert apl.status_code == 200
    apl_data = apl.json()
    assert apl_data["ficarao_pendentes_myp"] == 0
    assert apl_data["mantem_sync_myp"] == 3
    token = apl_data["undo_token"]
    assert token

    apos = _ler_entrada_e_sync_db(ids)
    assert all(data_ent == "2024-06-15" for data_ent, _ in apos.values())
    assert all(sync == 1 for _, sync in apos.values())

    insights = client.get("/api/dashboard/insights").json()
    bucket_90 = next(b for b in insights["aging"] if b["chave"] == "90_mais")
    assert bucket_90["skus"] == 3
    assert bucket_90["unidades"] == 6

    undo = client.post("/api/estoque/lote/desfazer", json={"token": token})
    assert undo.status_code == 200
    assert undo.json()["restaurados"] == 3

    restaurado = _ler_entrada_e_sync_db(ids)
    assert restaurado == estado_original


def test_lote_entrada_estoque_em_invalida_retorna_422(client):
    _, itens = _criar_lote_itens(client)
    ids = [itens[0]["id"]]

    r1 = client.post(
        "/api/estoque/lote/preview",
        json={"itens_ids": ids, "entrada_estoque_em": "15/06/2024"},
    )
    assert r1.status_code == 422

    r2 = client.post(
        "/api/estoque/lote/aplicar",
        json={"itens_ids": ids, "entrada_estoque_em": "2024-02-30"},
    )
    assert r2.status_code == 422


def test_compras_filtro_colecao_id(client):
    res1 = _upload_csv(
        client,
        "mypcards_WISU_2026-12-15.csv",
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco\r\n"
        "5001;yugioh_wisu-en010;Stake Your Soul!;10;12,00;18,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    )
    res2 = _upload_csv(
        client,
        "mypcards_INFO_2026-12-15.csv",
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco\r\n"
        "5002;yugioh_info-en010;Fiendsmith Engraver;10;12,00;18,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    )
    col1 = res1.json()["colecao_id"]
    col2 = res2.json()["colecao_id"]

    client.post(
        "/api/compras",
        json={
            "data": "2025-01-10",
            "tipo": "DISPLAY",
            "descricao": "Box WISU",
            "colecao_id": col1,
            "valor_total_centavos": 35000,
        },
    )
    client.post(
        "/api/compras",
        json={
            "data": "2025-02-10",
            "tipo": "DISPLAY",
            "descricao": "Box INFO",
            "colecao_id": col2,
            "valor_total_centavos": 42000,
        },
    )

    todas = client.get("/api/compras").json()
    assert len(todas) == 2

    filtradas_col1 = client.get(f"/api/compras?colecao_id={col1}").json()
    assert len(filtradas_col1) == 1
    assert filtradas_col1[0]["colecao_id"] == col1
    assert filtradas_col1[0]["descricao"] == "Box WISU"

    filtradas_col2 = client.get(f"/api/compras?colecao_id={col2}").json()
    assert len(filtradas_col2) == 1
    assert filtradas_col2[0]["colecao_id"] == col2
    assert filtradas_col2[0]["descricao"] == "Box INFO"


def test_hotfix_myp_userscript_aliases_e_trava_select(client):
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    userscript = (root / "userscripts" / "myp_assistido.user.js").read_text(encoding="utf-8")

    assert ("@version      2.1.0" in userscript or "@version      2.0.2" in userscript or "@version      2.0.1" in userscript or "@version      2.0.0" in userscript or "@version      1.9.1" in userscript or "@version      1.9" in userscript or "@version      1.8" in userscript or "@version      1.7.1" in userscript)
    assert "ALIASES_RARIDADE_MYP" in userscript
    for termo in ("'comum', 'common'", "'rara', 'rare'", "'super rara', 'super rare'", "'ultra rara', 'ultra rare'"):
        assert termo in userscript
    assert "ERRO_SELECT_NAO_ENCONTRADO" in userscript
    assert "Salvo c/ aviso de select" not in userscript

    estoque_js = client.get("/static/js/estoque.js").text
    assert "carregarPresetSessao" in estoque_js
    assert "manterPagina" in estoque_js
    assert "carregarItensColecao({ manterPagina: true, manterScroll: true })" in estoque_js


def test_desempate_precos_irmas_lote_radar_e_edicao_em_lote(client):
    col_id, item1 = _criar_item_catalogo(client)
    client.patch(f"/api/estoque/{item1['id']}", json={"quantidade": 1, "preco_venda_centavos": 1000})
    resp_v2 = client.post(
        "/api/estoque",
        json={
            "catalogo_id": item1["catalogo_id"],
            "idioma": item1["idioma"],
            "qualidade": item1["qualidade"],
            "raridade": item1["raridade"],
            "status": item1["status"],
            "quantidade": 2,
            "preco_venda_centavos": 1005,
            "observacao": "Pasta B",
        },
    )
    assert resp_v2.status_code == 200
    id2 = resp_v2.json()["id"]

    # 1) Precificação em lote: min_preco = 12,00 -> ambos iriam para 1200; um fica 1200 e o outro 1201
    r_prec = client.post(
        f"/api/colecoes/{col_id}/precificar-lote",
        json={
            "base": "min",
            "percentual": 0,
            "piso_centavos": 50,
            "arredondamento_centavos": 10,
            "escopo": "todos",
        },
    )
    assert r_prec.status_code == 200
    assert r_prec.json()["atualizados"] == 2
    assert r_prec.json()["desempatados"] == 1
    itens = {it["id"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    assert {itens[item1["id"]]["preco_venda_centavos"], itens[id2]["preco_venda_centavos"]} == {1200, 1201}

    # 2) Radar reprecificação seletiva: +25% sobre 12,00 = 1500 -> um fica 1500 e o outro 1501
    r_rad = client.post(
        "/api/estoque/reprecificar-selecionados",
        json={
            "itens_ids": [item1["id"], id2],
            "base": "min",
            "percentual": 25,
            "piso_centavos": 50,
            "arredondamento_centavos": 10,
        },
    )
    assert r_rad.status_code == 200
    assert r_rad.json()["desempatados"] == 1
    itens = {it["id"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    assert {itens[item1["id"]]["preco_venda_centavos"], itens[id2]["preco_venda_centavos"]} == {1500, 1501}

    # 3) Edição em lote com reprecificar fixo_centavos=2000 -> um fica 2000 e o outro 2001
    r_lote = client.post(
        "/api/estoque/lote/aplicar",
        json={
            "itens_ids": [item1["id"], id2],
            "reprecificar": {
                "modo": "fixo_centavos",
                "valor_centavos": 2000,
                "piso_centavos": 50,
                "arredondamento_centavos": 10,
            },
        },
    )
    assert r_lote.status_code == 200
    assert r_lote.json()["desempatados"] == 1
    itens = {it["id"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    assert {itens[item1["id"]]["preco_venda_centavos"], itens[id2]["preco_venda_centavos"]} == {2000, 2001}


def test_mesclar_duplicadas_estoque(client):
    col_id, base = _criar_item_catalogo(client)
    client.patch(f"/api/estoque/{base['id']}", json={"quantidade": 2, "preco_venda_centavos": 1200, "observacao": "Pasta A"})

    # Extra 1: não sincronizada no MYP
    extra_local = client.post(
        "/api/estoque",
        json={
            "catalogo_id": base["catalogo_id"],
            "idioma": base["idioma"],
            "qualidade": base["qualidade"],
            "raridade": base["raridade"],
            "status": base["status"],
            "quantidade": 3,
            "preco_venda_centavos": 1201,
            "observacao": "Pasta B",
        },
    ).json()["id"]

    # Extra 2: já sincronizada no MYP (deve ser escolhida como sobrevivente por ter idestoque_myp)
    extra_myp = client.post(
        "/api/estoque",
        json={
            "catalogo_id": base["catalogo_id"],
            "idioma": base["idioma"],
            "qualidade": base["qualidade"],
            "raridade": base["raridade"],
            "status": base["status"],
            "quantidade": 1,
            "preco_venda_centavos": 1202,
            "observacao": "Pasta A | Topo",
        },
    ).json()["id"]
    with database.get_conn() as conn:
        conn.execute(
            "UPDATE estoque_itens SET idestoque_myp = '998877', ja_no_myp = 1 WHERE id = ?",
            (extra_myp,),
        )
        conn.execute(
            "UPDATE estoque_itens SET ja_no_myp = 0, idestoque_myp = '' WHERE id = ?",
            (base["id"],),
        )

    resp = client.post(
        "/api/estoque/mesclar-duplicadas",
        json={"itens_ids": [base["id"], extra_local, extra_myp]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["sobrevivente_id"] == extra_myp
    assert data["quantidade_final"] == 6
    assert data["observacao_final"] == "Pasta A | Topo | Pasta B"
    assert data["removidos"] == 2
    assert data["marcados_zerar_myp"] == 0

    # Testar também cenário onde excedente já está no MYP (deve zerar em vez de deletar)
    extra_myp2 = client.post(
        "/api/estoque",
        json={
            "catalogo_id": base["catalogo_id"],
            "idioma": base["idioma"],
            "qualidade": base["qualidade"],
            "raridade": base["raridade"],
            "status": base["status"],
            "quantidade": 2,
            "preco_venda_centavos": 1205,
            "observacao": "Pasta C",
        },
    ).json()["id"]
    with database.get_conn() as conn:
        conn.execute("UPDATE estoque_itens SET ja_no_myp = 1 WHERE id = ?", (extra_myp2,))

    resp2 = client.post(
        "/api/estoque/mesclar-duplicadas",
        json={"itens_ids": [extra_myp, extra_myp2]},
    )
    assert resp2.status_code == 200
    d2 = resp2.json()
    assert d2["sobrevivente_id"] == extra_myp
    assert d2["quantidade_final"] == 8
    assert d2["marcados_zerar_myp"] == 1
    assert d2["removidos"] == 0


def test_userscript_v19_duplicadas_add_estoque_e_raridades():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    userscript = (root / "userscripts" / "myp_assistido.user.js").read_text(encoding="utf-8")

    assert "@version      2.1.0" in userscript or "@version      2.0.2" in userscript or "@version      2.0.1" in userscript or "@version      2.0.0" in userscript or "@version      1.9.1" in userscript
    assert "v2.1.0" in userscript or "v2.0.2" in userscript or "v2.0.1" in userscript or "v2.0.0" in userscript or "v1.9.1" in userscript
    assert "acaoReg !== 'CRIAR'" in userscript
    assert "ERRO_DUPLICADA_MYP" in userscript
    assert "lerErroValidacaoLinha" in userscript
    assert "add-estoque" in userscript
    assert "platinum secret rares" in userscript
    assert "\\u2018\\u2019" in userscript or "’" in userscript


def test_exportar_myp_bloqueia_colisao_preco_e_marca_acao_criar(client):
    import csv
    import io

    col_id, base = _criar_item_catalogo(client)
    client.patch(f"/api/estoque/{base['id']}", json={"quantidade": 2, "preco_venda_centavos": 50})
    with database.get_conn() as conn:
        conn.execute(
            "UPDATE estoque_itens SET idestoque_myp = '13163164', ja_no_myp = 1, sincronizado_myp = 1 WHERE id = ?",
            (base["id"],),
        )

    nova_id = client.post(
        "/api/estoque",
        json={
            "catalogo_id": base["catalogo_id"],
            "idioma": base["idioma"],
            "qualidade": base["qualidade"],
            "raridade": base["raridade"],
            "status": base["status"],
            "quantidade": 1,
            "preco_venda_centavos": 50,
            "observacao": "Pasta 2",
        },
    ).json()["id"]

    # Colisão de mesma variante e mesmo preço deve bloquear exportação com HTTP 400
    r_bloq = client.get(f"/api/colecoes/{col_id}/exportar-myp?modo=pendentes")
    assert r_bloq.status_code == 400
    assert "Desempatar +R$ 0,01" in r_bloq.json()["detail"]

    # Desempatar em 1 clique sobe a nova linha para R$ 0,51
    r_des = client.post(f"/api/colecoes/{col_id}/desempatar-precos")
    assert r_des.status_code == 200
    assert r_des.json()["desempatados"] == 1

    # Agora a exportação deve retornar HTTP 200 com acao == CRIAR e preço 0,51
    r_ok = client.get(f"/api/colecoes/{col_id}/exportar-myp?modo=pendentes")
    assert r_ok.status_code == 200
    texto = r_ok.content.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(texto), delimiter=";"))
    assert len(rows) == 1
    assert int(rows[0]["item_id_local"]) == nova_id
    assert rows[0]["acao"] == "CRIAR"
    assert rows[0]["preco"] == "0,51"


def test_sync_log_bloqueia_conflito_idestoque_duplicado(client):
    col_id, base = _criar_item_catalogo(client)
    client.patch(f"/api/estoque/{base['id']}", json={"quantidade": 2, "preco_venda_centavos": 50})
    with database.get_conn() as conn:
        conn.execute(
            "UPDATE estoque_itens SET idestoque_myp = '13163164', ja_no_myp = 1, sincronizado_myp = 1 WHERE id = ?",
            (base["id"],),
        )

    outra_id = client.post(
        "/api/estoque",
        json={
            "catalogo_id": base["catalogo_id"],
            "idioma": base["idioma"],
            "qualidade": base["qualidade"],
            "raridade": base["raridade"],
            "status": base["status"],
            "quantidade": 1,
            "preco_venda_centavos": 51,
            "observacao": "Pasta 2",
        },
    ).json()["id"]

    log_csv = "\r\n".join([
        "item_id_local;idestoque_final;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade;preco;acao;sync_resultado;detalhe",
        f"{outra_id};13163164;5001;yugioh_wisu-en010;Stake Your Soul!;PT;NM - Quase nova;Ultra Rara;Vender;1;0,51;ATUALIZAR;OK;Salvo no MYP",
    ])
    r_log = _upload_csv(client, "log_sync_myp_WISU_2026-12-17_100000.csv", log_csv)
    assert r_log.status_code == 200
    body = r_log.json()
    assert body["total_ok"] == 0
    assert body["total_falhas"] == 1
    assert body["detalhes"][0]["resultado"] == "CONFLITO_ID_ESTOQUE"

    with database.get_conn() as conn:
        row_outra = conn.execute("SELECT idestoque_myp, sincronizado_myp FROM estoque_itens WHERE id = ?", (outra_id,)).fetchone()
        assert (row_outra["idestoque_myp"] or "") == ""
        assert row_outra["sincronizado_myp"] == 0
