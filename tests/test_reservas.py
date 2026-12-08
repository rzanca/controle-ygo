def _upload_csv(client, filename: str, content: str):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": "", "colecao_slug_manual": ""},
    )


def _setup_estoque(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "9001;yugioh_mams-en001;Blue-Eyes White Dragon;10;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "9002;yugioh_mams-en002;Dark Magician;5;20,00;25,00;PT;NM - Quase nova;Secret Rare;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_RES_2026-12-08.csv", cat_csv).json()["colecao_id"]
    itens = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    it1 = itens["yugioh_mams-en001"]
    it2 = itens["yugioh_mams-en002"]
    client.patch(f"/api/estoque/{it1['id']}", json={"quantidade": 4, "preco_venda_centavos": 1200})
    client.patch(f"/api/estoque/{it2['id']}", json={"quantidade": 2, "preco_venda_centavos": 2500})
    client.post(f"/api/colecoes/{col_id}/marcar-sincronizado")
    return col_id, it1["id"], it2["id"]


def test_reserva_nao_altera_estoque_nem_mei_e_integra_visual(client):
    col_id, item1_id, _ = _setup_estoque(client)
    cli = client.post("/api/clientes", json={"nome": "Carlos"}).json()

    dash_antes = client.get("/api/dashboard").json()
    rel_antes = client.get("/api/financeiro/relatorio-mensal?mes=2026-12").json()

    # Cria reserva com 3 unidades (de 4 em estoque) e validade vencida
    res = client.post(
        "/api/reservas",
        json={
            "valido_ate": "2020-01-01",
            "cliente_id": cli["id"],
            "observacao": "Segurar até sexta",
            "itens": [{"estoque_item_id": item1_id, "quantidade": 3, "preco_unitario_centavos": 1200}],
        },
    )
    assert res.status_code == 200
    res_id = res.json()["id"]

    # Estoque e sincronizado_myp permanecem intactos; campos visuais refletem reserva
    col_itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    alvo_col = next(x for x in col_itens if x["id"] == item1_id)
    assert alvo_col["quantidade"] == 4
    assert alvo_col["sincronizado_myp"] == 1
    assert alvo_col["qtd_reservada"] == 3
    assert alvo_col["qtd_disponivel_visual"] == 1

    global_itens = client.get("/api/estoque/global").json()["itens"]
    alvo_global = next(x for x in global_itens if x["id"] == item1_id)
    assert alvo_global["qtd_reservada"] == 3
    assert alvo_global["qtd_disponivel_visual"] == 1

    busca_itens = client.get("/api/estoque/busca?q=Blue-Eyes").json()
    alvo_busca = next(x for x in busca_itens if x["id"] == item1_id)
    assert alvo_busca["qtd_reservada"] == 3
    assert alvo_busca["qtd_disponivel_visual"] == 1

    # Dashboard e Relatório MEI não são afetados
    dash_depois = client.get("/api/dashboard").json()
    rel_depois = client.get("/api/financeiro/relatorio-mensal?mes=2026-12").json()
    assert dash_depois == dash_antes
    assert rel_depois == rel_antes

    # Listagem de reservas mostra vencida=True e badges globais contabilizam
    lista = client.get("/api/reservas?status=ATIVA").json()
    assert len(lista) == 1
    assert lista[0]["id"] == res_id
    assert lista[0]["vencida"] is True
    assert lista[0]["qtd_cartas"] == 3
    assert lista[0]["total_centavos"] == 3600

    badges = client.get("/api/resumo-badges").json()
    assert badges["reservas_ativas"] == 1
    assert badges["reservas_vencidas"] == 1


def test_converter_reserva_em_venda_e_cancelar_reserva(client):
    col_id, item1_id, item2_id = _setup_estoque(client)

    # Reserva 1: será convertida em venda
    r1 = client.post(
        "/api/reservas",
        json={
            "valido_ate": "2099-12-31",
            "comprador": "Ana",
            "itens": [{"estoque_item_id": item1_id, "quantidade": 2, "preco_unitario_centavos": 1200}],
        },
    ).json()

    venda = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-08",
            "canal": "PRESENCIAL",
            "comprador": "Ana",
            "reserva_id": r1["id"],
            "itens": [{"estoque_item_id": item1_id, "quantidade": 2, "preco_unitario_centavos": 1200}],
        },
    )
    assert venda.status_code == 200
    venda_id = venda.json()["id"]

    convertidas = client.get("/api/reservas?status=CONVERTIDA").json()
    assert len(convertidas) == 1
    assert convertidas[0]["id"] == r1["id"]
    assert convertidas[0]["venda_id"] == venda_id

    col_itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    alvo1 = next(x for x in col_itens if x["id"] == item1_id)
    assert alvo1["quantidade"] == 2
    assert alvo1["qtd_reservada"] == 0
    assert alvo1["qtd_disponivel_visual"] == 2

    # Reserva 2: será cancelada (libera trava visual sem alterar estoque)
    r2 = client.post(
        "/api/reservas",
        json={
            "valido_ate": "2099-12-31",
            "comprador": "Beto",
            "itens": [{"estoque_item_id": item2_id, "quantidade": 2, "preco_unitario_centavos": 2500}],
        },
    ).json()

    col_itens_antes = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    alvo2_antes = next(x for x in col_itens_antes if x["id"] == item2_id)
    assert alvo2_antes["qtd_reservada"] == 2
    assert alvo2_antes["qtd_disponivel_visual"] == 0

    canc = client.patch(f"/api/reservas/{r2['id']}", json={"status": "CANCELADA"})
    assert canc.status_code == 200
    assert canc.json()["status"] == "CANCELADA"

    col_itens_dep = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    alvo2_dep = next(x for x in col_itens_dep if x["id"] == item2_id)
    assert alvo2_dep["quantidade"] == 2
    assert alvo2_dep["qtd_reservada"] == 0
    assert alvo2_dep["qtd_disponivel_visual"] == 2
