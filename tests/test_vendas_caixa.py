import csv
import io


def _upload_csv(client, filename: str, content: str, colecao_id: str = ""):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": colecao_id, "colecao_slug_manual": ""},
    )


def _setup_colecao_e_itens(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "7001;yugioh_mams-en050;Dark Magician;10;20,00;25,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "7002;yugioh_mams-en051;Red-Eyes Black Dragon;8;15,00;18,00;PT;NM - Quase nova;Rara Secreta;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-07.csv", cat_csv).json()["colecao_id"]
    itens = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    client.patch(f"/api/estoque/{itens['yugioh_mams-en050']['id']}", json={"quantidade": 5, "preco_venda_centavos": 2500})
    client.patch(f"/api/estoque/{itens['yugioh_mams-en051']['id']}", json={"quantidade": 4, "preco_venda_centavos": 1800})
    return col_id, itens["yugioh_mams-en050"], itens["yugioh_mams-en051"]


def test_filtros_historico_e_exportar_csv_vendas(client):
    _, item_dm, item_re = _setup_colecao_e_itens(client)
    cli1 = client.post("/api/clientes", json={"nome": "Alice", "cidade": "Porto Alegre"}).json()
    cli2 = client.post("/api/clientes", json={"nome": "Bruno", "cidade": "Curitiba"}).json()

    # Venda 1: MYP, PAGO, Alice, 2026-12-01
    v1 = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-01",
            "canal": "MYP",
            "cliente_id": cli1["id"],
            "forma_pagamento": "PIX",
            "status_pagamento": "PAGO",
            "taxa_myp_centavos": 500,
            "frete_recebido_centavos": 1200,
            "frete_custo_real_centavos": 1000,
            "custo_embalagem_centavos": 100,
            "observacao": "Envio carta registrada",
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 2, "preco_unitario_centavos": 2500}],
        },
    ).json()
    # subtotal=5000, taxa=500, saldo_frete=1200-1000-100=100 -> liquido=4600
    assert v1["liquido_centavos"] == 4600

    # Venda 2: PRESENCIAL, PENDENTE, Bruno, 2026-12-05
    v2 = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-05",
            "canal": "PRESENCIAL",
            "cliente_id": cli2["id"],
            "desconto_centavos": 300,
            "forma_pagamento": "DINHEIRO",
            "status_pagamento": "PENDENTE",
            "observacao": "Entrega no torneio",
            "itens": [{"estoque_item_id": item_re["id"], "quantidade": 1, "preco_unitario_centavos": 1800}],
        },
    ).json()
    # subtotal=1800, desconto=300 -> bruto_final=1500, liquido=1500
    assert v2["liquido_centavos"] == 1500

    # Geral sem filtros
    geral = client.get("/api/vendas").json()
    assert geral["resumo"] == {
        "qtd_vendas": 2,
        "qtd_cartas": 3,
        "bruto_total": 6500,
        "liquido_total": 6100,
        "pendente_total": 1500,
    }

    # Filtro por canal
    myp = client.get("/api/vendas?canal=MYP").json()
    assert myp["resumo"]["qtd_vendas"] == 1
    assert myp["vendas"][0]["id"] == v1["id"]

    # Filtro por status_pagamento
    pend = client.get("/api/vendas?status_pagamento=PENDENTE").json()
    assert pend["resumo"]["qtd_vendas"] == 1
    assert pend["resumo"]["pendente_total"] == 1500

    # Filtro por cliente_id
    por_cli = client.get(f"/api/vendas?cliente_id={cli1['id']}").json()
    assert por_cli["resumo"]["qtd_vendas"] == 1
    assert por_cli["vendas"][0]["cliente_id"] == cli1["id"]

    # Filtro por intervalo de data
    por_data = client.get("/api/vendas?data_ini=2026-12-04&data_fim=2026-12-06").json()
    assert por_data["resumo"]["qtd_vendas"] == 1
    assert por_data["vendas"][0]["id"] == v2["id"]

    # Busca textual q por código/nome da carta e por observação
    q_codigo = client.get("/api/vendas?q=mams-en050").json()
    assert q_codigo["resumo"]["qtd_vendas"] == 1
    assert q_codigo["vendas"][0]["id"] == v1["id"]

    q_nome = client.get("/api/vendas?q=Red-Eyes").json()
    assert q_nome["resumo"]["qtd_vendas"] == 1
    assert q_nome["vendas"][0]["id"] == v2["id"]

    q_obs = client.get("/api/vendas?q=torneio").json()
    assert q_obs["resumo"]["qtd_vendas"] == 1
    assert q_obs["vendas"][0]["id"] == v2["id"]

    # Exportação CSV respeitando filtros, UTF-8 BOM, separador ; e colunas esperadas
    csv_resp = client.get("/api/vendas/exportar-csv?canal=MYP")
    assert csv_resp.status_code == 200
    assert csv_resp.content.startswith(b"\xef\xbb\xbf")

    texto = csv_resp.content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(texto), delimiter=";")
    expected_cols = [
        "id_venda", "data", "canal", "cliente", "forma_pagamento", "status_pagamento",
        "qtd_cartas", "subtotal", "desconto", "bruto_final", "taxa_myp",
        "frete_recebido", "frete_pago", "embalagem", "liquido", "observacao", "itens",
    ]
    assert reader.fieldnames == expected_cols
    linhas = list(reader)
    assert len(linhas) == 1
    assert linhas[0]["id_venda"] == str(v1["id"])
    assert linhas[0]["canal"] == "MYP"
    assert linhas[0]["cliente"] == "Alice"
    assert linhas[0]["liquido"] == "46,00"
    assert "Dark Magician" in linhas[0]["itens"]


def test_regras_venda_estoque_insuficiente_cliente_novo_e_patch(client):
    col_id, item_dm, _ = _setup_colecao_e_itens(client)

    # Estoque insuficiente -> 400 sem abater estoque
    erro = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-07",
            "canal": "PRESENCIAL",
            "comprador": "Avulso",
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 99, "preco_unitario_centavos": 2500}],
        },
    )
    assert erro.status_code == 400
    item_pos_erro = next(
        x for x in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"] if x["id"] == item_dm["id"]
    )
    assert item_pos_erro["quantidade"] == 5

    # Venda MYP com nome avulso + salvar_cliente_novo=True e cálculo exato de liquido_centavos
    r_venda = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-07",
            "canal": "MYP",
            "comprador": "Cliente Novo Auto",
            "salvar_cliente_novo": True,
            "desconto_centavos": 100,
            "status_pagamento": "PENDENTE",
            "taxa_myp_centavos": 450,
            "frete_recebido_centavos": 1500,
            "frete_custo_real_centavos": 1100,
            "custo_embalagem_centavos": 150,
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 2, "preco_unitario_centavos": 2500}],
        },
    )
    assert r_venda.status_code == 200
    venda = r_venda.json()
    # subtotal=5000 - desconto=100 - taxa=450 + (1500 - 1100 - 150) = 4700
    assert venda["liquido_centavos"] == 4700

    clientes = client.get("/api/clientes").json()
    cli_criado = next(c for c in clientes if c["nome"] == "Cliente Novo Auto")
    vendas_list = client.get("/api/vendas").json()["vendas"]
    assert vendas_list[0]["cliente_id"] == cli_criado["id"]

    # Dashboard mostra a_receber = 4700 antes do PATCH
    dash_antes = client.get("/api/dashboard?mes=2026-12").json()
    assert dash_antes["vendas"]["a_receber"] == 4700

    # PATCH /api/vendas/{id} altera status_pagamento para PAGO e observacao, zerando a_receber
    r_patch = client.patch(
        f"/api/vendas/{venda['id']}",
        json={"status_pagamento": "PAGO", "observacao": "Quitado via PIX"},
    )
    assert r_patch.status_code == 200

    dash_depois = client.get("/api/dashboard?mes=2026-12").json()
    assert dash_depois["vendas"]["a_receber"] == 0
    venda_atualizada = client.get("/api/vendas").json()["vendas"][0]
    assert venda_atualizada["status_pagamento"] == "PAGO"
    assert venda_atualizada["observacao"] == "Quitado via PIX"


def test_clientes_renomear_propaga_e_excluir_mantem_historico(client):
    _, item_dm, _ = _setup_colecao_e_itens(client)
    cli = client.post("/api/clientes", json={"nome": "Carlos Antigo"}).json()

    v = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-07",
            "canal": "PRESENCIAL",
            "cliente_id": cli["id"],
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 1, "preco_unitario_centavos": 2500}],
        },
    ).json()

    r_ren = client.patch(f"/api/clientes/{cli['id']}", json={"nome": "Carlos Novo"})
    assert r_ren.status_code == 200
    vendas_pos_ren = client.get("/api/vendas").json()["vendas"]
    assert vendas_pos_ren[0]["comprador"] == "Carlos Novo"

    r_del = client.delete(f"/api/clientes/{cli['id']}")
    assert r_del.status_code == 200
    assert client.get("/api/clientes").json() == []

    vendas_pos_del = client.get("/api/vendas").json()["vendas"]
    assert len(vendas_pos_del) == 1
    assert vendas_pos_del[0]["id"] == v["id"]
    assert vendas_pos_del[0]["comprador"] == "Carlos Novo"


def test_financeiro_roi_dashboard_e_backup(client):
    col_id, item_dm, _ = _setup_colecao_e_itens(client)

    # Compra vinculada à coleção
    c_resp = client.post(
        "/api/compras",
        json={
            "data": "2026-12-02",
            "tipo": "Booster Box",
            "descricao": "Box MAMS",
            "colecao_id": col_id,
            "valor_total_centavos": 10000,
            "observacao": "Fornecedor X",
        },
    )
    assert c_resp.status_code == 200
    compra_id = c_resp.json()["id"]
    assert len(client.get("/api/compras").json()) == 1

    # Despesa operacional
    d_resp = client.post(
        "/api/despesas",
        json={
            "data": "2026-12-03",
            "categoria": "Embalagem",
            "descricao": "Sleeves e toploaders",
            "valor_centavos": 1500,
        },
    )
    assert d_resp.status_code == 200
    despesa_id = d_resp.json()["id"]
    assert len(client.get("/api/despesas").json()) == 1

    # Venda de 2 unidades do item_dm (5 -> 3 restantes; item_re tem 4 -> total 7 unidades restantes)
    client.post(
        "/api/vendas",
        json={
            "data": "2026-12-07",
            "canal": "PRESENCIAL",
            "comprador": "Comprador ROI",
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 2, "preco_unitario_centavos": 2500}],
        },
    )

    dash = client.get("/api/dashboard?mes=2026-12").json()
    # fluxo_caixa = liquido_vendas (5000) - total_compras (10000) - total_despesas (1500) = -6500
    assert dash["total_compras"] == 10000
    assert dash["total_despesas"] == 1500
    assert dash["fluxo_caixa"] == -6500

    roi = next(r for r in dash["roi_colecoes"] if r["id"] == col_id)
    assert roi["investido"] == 10000
    assert roi["vendido_bruto"] == 5000
    assert roi["unidades_restantes"] == 7

    # DELETE compras e despesas
    assert client.delete(f"/api/compras/{compra_id}").status_code == 200
    assert client.delete(f"/api/despesas/{despesa_id}").status_code == 200
    assert client.get("/api/compras").json() == []
    assert client.get("/api/despesas").json() == []

    # GET / retorna HTML 200 e GET /api/backup retorna binário SQLite 200
    home = client.get("/")
    assert home.status_code == 200
    assert "text/html" in home.headers.get("content-type", "")

    backup = client.get("/api/backup")
    assert backup.status_code == 200
    assert backup.content.startswith(b"SQLite format 3\x00")
