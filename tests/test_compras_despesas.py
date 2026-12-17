from services.compras import calcular_rateio_compra


def _upload_csv(client, filename: str, content: str):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": "", "colecao_slug_manual": ""},
    )


def test_rateio_compra_centavos_exato():
    itens = [
        {"colecao_id": 1, "descricao": "Box A", "quantidade": 1, "valor_centavos": 10000},
        {"colecao_id": 2, "descricao": "Box B", "quantidade": 1, "valor_centavos": 20000},
        {"colecao_id": 3, "descricao": "Box C", "quantidade": 1, "valor_centavos": 30000},
    ]
    total, rateados = calcular_rateio_compra(itens, frete_centavos=1000, desconto_centavos=300)
    assert total == 60700
    assert sum(it["custo_efetivo_centavos"] for it in rateados) == 60700


def test_compra_pai_filho_rateio_no_roi_e_legada(client):
    c1_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "1001;yugioh_wisu-en001;Razen;5;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    c2_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "1002;yugioh_info-en001;Fiendsmith;5;20,00;25,00;PT;NM - Quase nova;Secret Rare;Vender;;",
    ])
    col1 = _upload_csv(client, "mypcards_WISU_2026-12-15.csv", c1_csv).json()["colecao_id"]
    col2 = _upload_csv(client, "mypcards_INFO_2026-12-15.csv", c2_csv).json()["colecao_id"]

    # Compra Pai/Filho com 2 coleções + frete compartilhado (10000 + 20000 + 3000 frete = 33000)
    r_pf = client.post(
        "/api/compras",
        json={
            "data": "2026-12-10",
            "tipo": "SELADO",
            "descricao": "Pedido Distribuidora",
            "fornecedor": "Distribuidora X",
            "frete_centavos": 3000,
            "desconto_centavos": 0,
            "itens": [
                {"colecao_id": col1, "descricao": "1x Box WISU", "quantidade": 1, "valor_centavos": 10000},
                {"colecao_id": col2, "descricao": "1x Box INFO", "quantidade": 1, "valor_centavos": 20000},
            ],
        },
    )
    assert r_pf.status_code == 200
    assert r_pf.json()["valor_total_centavos"] == 33000
    compra_pf_id = r_pf.json()["id"]

    # Compra legada simples para col1 (+5000)
    r_leg = client.post(
        "/api/compras",
        json={
            "data": "2026-12-11",
            "tipo": "AVULSA",
            "descricao": "Lote avulso WISU",
            "colecao_id": col1,
            "valor_total_centavos": 5000,
        },
    )
    assert r_leg.status_code == 200

    dash = client.get("/api/dashboard").json()
    roi_map = {r["id"]: r["investido"] for r in dash["roi_colecoes"]}
    # Rateio exato: col1 recebe 11000 da Pai/Filho + 5000 legada = 16000; col2 recebe 22000
    assert roi_map[col1] == 16000
    assert roi_map[col2] == 22000

    # Filtro colecao_id deve encontrar a compra Pai/Filho mesmo quando vinculada via compra_itens
    filtradas_col2 = client.get(f"/api/compras?colecao_id={col2}").json()
    assert len(filtradas_col2) == 1
    assert filtradas_col2[0]["id"] == compra_pf_id
    assert len(filtradas_col2[0]["itens"]) == 2


def test_patch_duplicar_filtros_compras_despesas_e_graficos(client):
    r_cp = client.post(
        "/api/compras",
        json={
            "data": "2026-12-01",
            "tipo": "SELADO",
            "descricao": "Display Inicial",
            "fornecedor": "Loja Alfa",
            "valor_total_centavos": 25000,
            "jogo": "YGO",
        },
    )
    assert r_cp.status_code == 200
    cp_id = r_cp.json()["id"]

    r_upd = client.patch(
        f"/api/compras/{cp_id}",
        json={"descricao": "Display Editado", "valor_total_centavos": 27000, "fornecedor": "Loja Beta"},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["descricao"] == "Display Editado"
    assert r_upd.json()["valor_total_centavos"] == 27000

    r_dup = client.post(f"/api/compras/{cp_id}/duplicar", json={"data": "2026-12-15"})
    assert r_dup.status_code == 200
    assert r_dup.json()["id"] != cp_id

    assert len(client.get("/api/compras?q=Beta").json()) == 2

    r_dp = client.post(
        "/api/despesas",
        json={"data": "2026-12-02", "categoria": "SLEEVES", "descricao": "Shields", "valor_centavos": 4000},
    )
    assert r_dp.status_code == 200
    dp_id = r_dp.json()["id"]

    r_dp_upd = client.patch(f"/api/despesas/{dp_id}", json={"categoria": "EMBALAGEM", "valor_centavos": 4500})
    assert r_dp_upd.status_code == 200
    assert r_dp_upd.json()["categoria"] == "EMBALAGEM"
    assert r_dp_upd.json()["valor_centavos"] == 4500

    r_dp_dup = client.post(f"/api/despesas/{dp_id}/duplicar", json={"data": "2026-12-16"})
    assert r_dp_dup.status_code == 200

    assert len(client.get("/api/despesas?categoria=EMBALAGEM&q=Shields").json()) == 2

    graf = client.get("/api/financeiro/resumo-graficos?meses=6")
    assert graf.status_code == 200
    body = graf.json()
    assert len(body["serie_mensal"]) == 6
    assert body["despesas_por_categoria"][0]["categoria"] == "EMBALAGEM"
