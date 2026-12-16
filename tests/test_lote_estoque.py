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
