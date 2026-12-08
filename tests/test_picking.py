def _upload_csv(client, filename: str, content: str):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": "", "colecao_slug_manual": ""},
    )


def _setup_itens_em_pastas(client):
    csv_a = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "101;yugioh_mams-en002;Carta B;10;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "102;yugioh_mams-en001;Carta A;10;15,00;18,00;PT;NM - Quase nova;Secret Rare;Vender;;",
    ])
    col_a = _upload_csv(client, "mypcards_COL_A_2026-12-08.csv", csv_a).json()["colecao_id"]
    itens_a = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_a}/itens").json()["itens"]}

    csv_b = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "201;yugioh_ra03-en010;Carta C;10;20,00;25,00;EN;NM - Quase nova;Comum;Vender;;",
    ])
    col_b = _upload_csv(client, "mypcards_COL_B_2026-12-08.csv", csv_b).json()["colecao_id"]
    itens_b = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_b}/itens").json()["itens"]}

    id_p2 = itens_a["yugioh_mams-en002"]["id"]
    id_p1 = itens_a["yugioh_mams-en001"]["id"]
    id_sem = itens_b["yugioh_ra03-en010"]["id"]

    client.patch(f"/api/estoque/{id_p2}", json={"quantidade": 3, "preco_venda_centavos": 1000, "observacao": "Pasta 2"})
    client.patch(f"/api/estoque/{id_p1}", json={"quantidade": 3, "preco_venda_centavos": 1500, "observacao": "Pasta 1"})
    client.patch(f"/api/estoque/{id_sem}", json={"quantidade": 3, "preco_venda_centavos": 2000, "observacao": ""})

    return id_p2, id_p1, id_sem


def test_picking_venda_ordenacao_totais_e_404(client):
    id_p2, id_p1, id_sem = _setup_itens_em_pastas(client)

    # Cria venda com itens fora de ordem e taxas internas MYP
    venda = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-08",
            "canal": "MYP",
            "comprador": "Cliente Teste",
            "desconto_centavos": 500,
            "taxa_myp_centavos": 400,
            "frete_recebido_centavos": 1200,
            "frete_custo_real_centavos": 950,
            "custo_embalagem_centavos": 150,
            "itens": [
                {"estoque_item_id": id_sem, "quantidade": 1, "preco_unitario_centavos": 2000},
                {"estoque_item_id": id_p2, "quantidade": 2, "preco_unitario_centavos": 1000},
                {"estoque_item_id": id_p1, "quantidade": 1, "preco_unitario_centavos": 1500},
            ],
        },
    ).json()

    resp = client.get(f"/api/vendas/{venda['id']}/picking")
    assert resp.status_code == 200
    data = resp.json()

    assert data["tipo"] == "VENDA"
    assert [it["local_pasta"] for it in data["itens"]] == ["Pasta 1", "Pasta 2", "Sem pasta definida"]
    assert data["totais"] == {
        "qtd_cartas": 4,
        "subtotal_centavos": 5500,       # 1500 + 2*1000 + 2000
        "desconto_centavos": 500,
        "frete_recebido_centavos": 1200,
        "total_cliente_centavos": 6200,  # 5500 - 500 + 1200
    }
    # Custos internos não podem vazar no payload de picking/comprovante
    assert "taxa_myp_centavos" not in data
    assert "frete_custo_real_centavos" not in data
    assert "custo_embalagem_centavos" not in data

    resp_404 = client.get("/api/vendas/999999/picking")
    assert resp_404.status_code == 404


def test_picking_reserva_ordenacao_e_404(client):
    id_p2, id_p1, id_sem = _setup_itens_em_pastas(client)

    res = client.post(
        "/api/reservas",
        json={
            "valido_ate": "2099-12-31",
            "comprador": "Reserva Teste",
            "itens": [
                {"estoque_item_id": id_sem, "quantidade": 1, "preco_unitario_centavos": 2000},
                {"estoque_item_id": id_p2, "quantidade": 1, "preco_unitario_centavos": 1000},
                {"estoque_item_id": id_p1, "quantidade": 2, "preco_unitario_centavos": 1500},
            ],
        },
    ).json()

    resp = client.get(f"/api/reservas/{res['id']}/picking")
    assert resp.status_code == 200
    data = resp.json()

    assert data["tipo"] == "RESERVA"
    assert data["valido_ate"] == "2099-12-31"
    assert [it["local_pasta"] for it in data["itens"]] == ["Pasta 1", "Pasta 2", "Sem pasta definida"]
    assert data["totais"]["qtd_cartas"] == 4
    assert data["totais"]["total_cliente_centavos"] == 6000

    resp_404 = client.get("/api/reservas/999999/picking")
    assert resp_404.status_code == 404
