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
