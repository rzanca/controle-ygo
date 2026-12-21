def _upload_csv(client, filename: str, content: str, colecao_id: str = ""):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": colecao_id, "colecao_slug_manual": ""},
    )


def test_estoque_global_retorna_ativos_e_pendentes_zerar(client):
    csv_mams = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "1001;yugioh_mams-en001;Blue-Eyes White Dragon;10;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "1002;yugioh_mams-en002;Dark Magician;8;5,00;7,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "1003;yugioh_mams-en003;Kuriboh;20;1,00;2,00;PT;NM - Quase nova;Comum;Vender;;",
    ])
    csv_op25 = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "2001;yugioh_op25-en001;Ash Blossom;15;8,00;10,00;PT;NM - Quase nova;Super Rara;Vender;;",
    ])

    col1 = _upload_csv(client, "mypcards_MAMS_2026-12-07.csv", csv_mams).json()["colecao_id"]
    col2 = _upload_csv(client, "mypcards_OP25_2026-12-07.csv", csv_op25).json()["colecao_id"]

    itens1 = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col1}/itens").json()["itens"]}
    itens2 = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col2}/itens").json()["itens"]}

    # Item 1: ativo em estoque
    client.patch(f"/api/estoque/{itens1['yugioh_mams-en001']['id']}", json={"quantidade": 2, "preco_venda_centavos": 1500})
    # Item 2: estava no MYP e agora zerou -> pendente ZERAR
    client.patch(f"/api/estoque/{itens1['yugioh_mams-en002']['id']}", json={"quantidade": 1, "preco_venda_centavos": 500})
    client.post(f"/api/colecoes/{col1}/marcar-sincronizado")
    client.patch(f"/api/estoque/{itens1['yugioh_mams-en002']['id']}", json={"quantidade": 0})
    # Item 3: zerado e nunca no MYP -> deve ser ignorado
    # Item 4 (outra coleção): ativo em estoque
    client.patch(f"/api/estoque/{itens2['yugioh_op25-en001']['id']}", json={"quantidade": 3, "preco_venda_centavos": 800})

    res = client.get("/api/estoque/global")
    assert res.status_code == 200
    data = res.json()
    codigos = {it["codigo"] for it in data["itens"]}
    assert codigos == {"yugioh_mams-en001", "yugioh_mams-en002", "yugioh_op25-en001"}
    assert "yugioh_mams-en003" not in codigos
    assert data["total_unidades"] == 5
    assert all(it.get("colecao_id") and it.get("colecao_nome") for it in data["itens"])
    assert "idiomas" in data["opcoes_globais"]


def test_radar_precos_limiares(client):
    csv_cat = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "3001;yugioh_rad-en001;Carta Abaixo;10;10,00;15,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "3002;yugioh_rad-en002;Carta Acima;10;10,00;15,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "3003;yugioh_rad-en003;Carta Normal;10;10,00;15,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_RAD_2026-12-07.csv", csv_cat).json()["colecao_id"]
    itens = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}

    client.patch(f"/api/estoque/{itens['yugioh_rad-en001']['id']}", json={"quantidade": 2, "preco_venda_centavos": 850})
    client.patch(f"/api/estoque/{itens['yugioh_rad-en002']['id']}", json={"quantidade": 1, "preco_venda_centavos": 1400})
    client.patch(f"/api/estoque/{itens['yugioh_rad-en003']['id']}", json={"quantidade": 1, "preco_venda_centavos": 1100})

    res = client.get("/api/estoque/radar-precos?abaixo_pct=10&acima_pct=30")
    assert res.status_code == 200
    data = res.json()
    resumo = data["resumo"]
    assert resumo["total_analisados"] == 3
    assert resumo["qtd_abaixo"] == 1
    assert resumo["qtd_acima"] == 1
    assert resumo["diferenca_potencial_centavos"] == 300

    assert len(data["itens"]) == 2
    assert data["itens"][0]["codigo"] == "yugioh_rad-en001"
    assert data["itens"][0]["alerta"] == "ABAIXO"
    assert data["itens"][0]["diff_pct"] == -15.0
    assert data["itens"][1]["codigo"] == "yugioh_rad-en002"
    assert data["itens"][1]["alerta"] == "ACIMA"
    assert data["itens"][1]["diff_pct"] == 40.0


def test_reprecificar_selecionados_seletivo_e_pendente_myp(client):
    csv_cat = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "4001;yugioh_sel-en001;Carta Um;10;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "4002;yugioh_sel-en002;Carta Dois;10;2,00;3,00;PT;NM - Quase nova;Comum;Vender;;",
        "4003;yugioh_sel-en003;Carta Tres;10;20,00;25,00;PT;NM - Quase nova;Secreta;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_SEL_2026-12-07.csv", csv_cat).json()["colecao_id"]
    itens = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}

    id1 = itens["yugioh_sel-en001"]["id"]
    id2 = itens["yugioh_sel-en002"]["id"]
    id3 = itens["yugioh_sel-en003"]["id"]

    client.patch(f"/api/estoque/{id1}", json={"quantidade": 1, "preco_venda_centavos": 800})
    client.patch(f"/api/estoque/{id2}", json={"quantidade": 1, "preco_venda_centavos": 100})
    client.patch(f"/api/estoque/{id3}", json={"quantidade": 1, "preco_venda_centavos": 2500})
    client.post(f"/api/colecoes/{col_id}/marcar-sincronizado")

    res = client.post(
        "/api/estoque/reprecificar-selecionados",
        json={
            "itens_ids": [id1, id2],
            "base": "min",
            "percentual": 10,
            "piso_centavos": 500,
            "arredondamento_centavos": 50,
        },
    )
    assert res.status_code == 200
    body_res = res.json()
    assert body_res["atualizados"] == 2
    assert body_res["sem_referencia"] == 0
    assert body_res["desempatados"] == 0
    assert body_res["undo_token"]

    depois = {it["id"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    assert depois[id1]["preco_venda_centavos"] == 1100
    assert depois[id1]["sincronizado_myp"] == 0
    assert depois[id1]["precificado_auto"] == 1

    # Min=200 + 10% = 220, mas piso=500 deve prevalecer
    assert depois[id2]["preco_venda_centavos"] == 500
    assert depois[id2]["sincronizado_myp"] == 0
    assert depois[id2]["precificado_auto"] == 1

    # Item não selecionado permanece intacto e sincronizado
    assert depois[id3]["preco_venda_centavos"] == 2500
    assert depois[id3]["sincronizado_myp"] == 1


def test_regressao_grade_estoque_global_obs_e_ativos_offline(client):
    csv_a = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "5001;yugioh_grd-en001;Carta Grade A;4;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    csv_b = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "5002;yugioh_grb-en001;Carta Grade B;7;5,00;6,00;PT;NM - Quase nova;Super Rara;Vender;;",
    ])
    col_a = _upload_csv(client, "mypcards_GRD_2026-12-07.csv", csv_a).json()["colecao_id"]
    col_b = _upload_csv(client, "mypcards_GRB_2026-12-07.csv", csv_b).json()["colecao_id"]

    id_a = client.get(f"/api/colecoes/{col_a}/itens").json()["itens"][0]["id"]
    id_b = client.get(f"/api/colecoes/{col_b}/itens").json()["itens"][0]["id"]

    client.patch(f"/api/estoque/{id_a}", json={"quantidade": 2, "preco_venda_centavos": 1000})
    client.patch(f"/api/estoque/{id_b}", json={"quantidade": 1, "preco_venda_centavos": 500})
    client.post(f"/api/colecoes/{col_a}/marcar-sincronizado")

    # Alterar apenas observacao mantem sincronizado_myp = 1
    res_obs = client.patch(f"/api/estoque/{id_a}", json={"observacao": "P1 | topo"})
    assert res_obs.status_code == 200
    assert res_obs.json()["sincronizado_myp"] == 1
    assert res_obs.json()["observacao"] == "P1 | topo"

    # Global retorna campos de mercado, reserva e colecao para multiplos itens
    res_global = client.get("/api/estoque/global")
    assert res_global.status_code == 200
    itens = res_global.json()["itens"]
    assert len(itens) == 2
    for it in itens:
        for campo in ("qtd_mercado", "qtd_reservada", "qtd_disponivel_visual", "colecao_id", "colecao_nome"):
            assert campo in it

    # Ativos estaticos 200 e 100% offline (sem CDN http:// ou https://)
    for rota in ("/", "/static/styles.css", "/static/js/estoque_grid.js"):
        resp = client.get(rota)
        assert resp.status_code == 200
        assert "http://" not in resp.text and "https://" not in resp.text
