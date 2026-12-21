import csv
from datetime import date, timedelta
import io

import database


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


def test_relatorio_mensal_mei_e_csv(client):
    col_id, item_dm, item_re = _setup_colecao_e_itens(client)

    # Venda MYP PAGO em 2026-12 (bruto=5000, taxa=400, frete_rec=1200, frete_pago=1000, emb=100 -> liquido=4700)
    client.post(
        "/api/vendas",
        json={
            "data": "2026-12-03",
            "canal": "MYP",
            "comprador": "Comprador MYP",
            "status_pagamento": "PAGO",
            "taxa_myp_centavos": 400,
            "frete_recebido_centavos": 1200,
            "frete_custo_real_centavos": 1000,
            "custo_embalagem_centavos": 100,
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 2, "preco_unitario_centavos": 2500}],
        },
    )

    # Venda PRESENCIAL PENDENTE em 2026-12 (subtotal=1800, desconto=300 -> bruto=1500, liquido=1500)
    client.post(
        "/api/vendas",
        json={
            "data": "2026-12-10",
            "canal": "PRESENCIAL",
            "comprador": "Comprador Presencial",
            "desconto_centavos": 300,
            "status_pagamento": "PENDENTE",
            "itens": [{"estoque_item_id": item_re["id"], "quantidade": 1, "preco_unitario_centavos": 1800}],
        },
    )

    # Venda de outro mês (2026-11) não deve entrar no relatório de 2026-12
    client.post(
        "/api/vendas",
        json={
            "data": "2026-11-28",
            "canal": "PRESENCIAL",
            "comprador": "Mes Anterior",
            "status_pagamento": "PAGO",
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 1, "preco_unitario_centavos": 2500}],
        },
    )

    # Compras em 2026-12 e 2026-11
    client.post(
        "/api/compras",
        json={"data": "2026-12-02", "tipo": "LOTE", "descricao": "Lote Dez", "colecao_id": col_id, "valor_total_centavos": 3000},
    )
    client.post(
        "/api/compras",
        json={"data": "2026-11-15", "tipo": "SELADO", "descricao": "Box Nov", "colecao_id": col_id, "valor_total_centavos": 9999},
    )

    # Despesas em múltiplas categorias em 2026-12 e 1 em 2026-11
    client.post("/api/despesas", json={"data": "2026-12-04", "categoria": "EMBALAGEM", "descricao": "Envelopes", "valor_centavos": 500})
    client.post("/api/despesas", json={"data": "2026-12-05", "categoria": "EMBALAGEM", "descricao": "Etiquetas", "valor_centavos": 300})
    client.post("/api/despesas", json={"data": "2026-12-06", "categoria": "MEI_IMPOSTO", "descricao": "DAS", "valor_centavos": 700})
    client.post("/api/despesas", json={"data": "2026-11-20", "categoria": "OUTROS", "descricao": "Antiga", "valor_centavos": 5000})

    r = client.get("/api/financeiro/relatorio-mensal?mes=2026-12")
    assert r.status_code == 200
    rel = r.json()

    assert rel["mes"] == "2026-12"
    assert rel["qtd_vendas"] == 2
    assert rel["qtd_cartas_vendidas"] == 3
    assert rel["faturamento_bruto_total"] == 6500
    assert rel["faturamento_bruto_myp"] == 5000
    assert rel["faturamento_bruto_presencial"] == 1500
    assert rel["receita_liquida_vendas"] == 6200
    assert rel["recebido_liquido_caixa"] == 4700
    assert rel["a_receber_pendente"] == 1500
    assert rel["qtd_vendas_pendentes"] == 1
    assert rel["total_compras_estoque"] == 3000
    assert rel["total_despesas_operacionais"] == 1500
    assert rel["despesas_por_categoria"] == [
        {"categoria": "EMBALAGEM", "qtd": 2, "total_centavos": 800},
        {"categoria": "MEI_IMPOSTO", "qtd": 1, "total_centavos": 700},
    ]
    assert rel["resultado_competencia"] == 1700
    assert rel["resultado_caixa"] == 200

    # Validação de formato inválido de mês
    assert client.get("/api/financeiro/relatorio-mensal?mes=2026-13").status_code == 400
    assert client.get("/api/financeiro/relatorio-mensal?mes=invalido").status_code == 400

    # Exportação CSV
    csv_resp = client.get("/api/financeiro/relatorio-mensal/csv?mes=2026-12")
    assert csv_resp.status_code == 200
    assert csv_resp.content.startswith(b"\xef\xbb\xbf")
    assert "relatorio_mei_2026-12.csv" in csv_resp.headers.get("content-disposition", "")

    texto = csv_resp.content.decode("utf-8-sig")
    assert ";" in texto
    assert "RELATORIO MENSAL MEI - 2026-12" in texto
    assert "DESPESAS POR CATEGORIA" in texto
    assert "LANCAMENTOS DO MES" in texto
    assert "Faturamento Bruto Total (MEI);65,00" in texto
    assert "Resultado Competencia;17,00" in texto
    assert "Resultado Caixa;2,00" in texto


def test_pastas_filtro_mes_financeiro_e_resumo_badges(client):
    col_id, item_dm, item_re = _setup_colecao_e_itens(client)

    # Observações / pastas (incluindo duplicada, com espaços e vazia)
    client.patch(f"/api/estoque/{item_dm['id']}", json={"observacao": "Pasta 2"})
    client.patch(f"/api/estoque/{item_re['id']}", json={"observacao": "  Pasta 1  "})
    client.post(
        "/api/estoque",
        json={
            "catalogo_id": item_dm["catalogo_id"],
            "idioma": "EN",
            "qualidade": "NM - Quase nova",
            "raridade": "Ultra Rara",
            "status": "Vender",
            "quantidade": 1,
            "preco_venda_centavos": None,
            "observacao": "Pasta 2",
        },
    )
    client.post(
        "/api/estoque",
        json={
            "catalogo_id": item_re["catalogo_id"],
            "idioma": "EN",
            "qualidade": "NM - Quase nova",
            "raridade": "Rara Secreta",
            "status": "Vender",
            "quantidade": 0,
            "observacao": "   ",
        },
    )
    pastas = client.get("/api/estoque/pastas").json()
    assert pastas == ["Pasta 1", "Pasta 2"]

    # Venda pendente para contar em vendas_pendentes
    client.post(
        "/api/vendas",
        json={
            "data": "2026-12-07",
            "canal": "PRESENCIAL",
            "comprador": "Teste Badge",
            "status_pagamento": "PENDENTE",
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 1, "preco_unitario_centavos": 2500}],
        },
    )

    badges = client.get("/api/resumo-badges").json()
    # item_dm (qtd=4, preco=2500, sync=0), item_re (qtd=4, preco=1800, sync=0),
    # nova var 1 (qtd=1, preco=None, sync=0), nova var 2 (qtd=0, ja_no_myp=0, sync=1)
    assert badges == {
        "pendentes_myp": 3,
        "sem_preco": 1,
        "vendas_pendentes": 1,
        "reservas_ativas": 0,
        "reservas_vencidas": 0,
        "bridge_inbox_pendentes": 0,
    }

    # Filtro ?mes=YYYY-MM em compras e despesas
    client.post("/api/compras", json={"data": "2026-12-02", "tipo": "LOTE", "descricao": "Compra Dez", "colecao_id": col_id, "valor_total_centavos": 2000})
    client.post("/api/compras", json={"data": "2026-11-15", "tipo": "LOTE", "descricao": "Compra Nov", "colecao_id": col_id, "valor_total_centavos": 1000})
    assert len(client.get("/api/compras").json()) == 2
    compras_dez = client.get("/api/compras?mes=2026-12").json()
    assert len(compras_dez) == 1
    assert compras_dez[0]["descricao"] == "Compra Dez"

    client.post("/api/despesas", json={"data": "2026-12-05", "categoria": "EMBALAGEM", "descricao": "Desp Dez", "valor_centavos": 500})
    client.post("/api/despesas", json={"data": "2026-11-10", "categoria": "OUTROS", "descricao": "Desp Nov", "valor_centavos": 300})
    assert len(client.get("/api/despesas").json()) == 2
    despesas_nov = client.get("/api/despesas?mes=2026-11").json()
    assert len(despesas_nov) == 1
    assert despesas_nov[0]["descricao"] == "Desp Nov"


def test_importar_pedido_myp_resolucao_duplicidade_e_calculo(client):
    # Prepara coleção com 2 cartas e aplica estoque MYP para ter idestoque_myp no item 1
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "7001;yugioh_mams-en050;Dark Magician;10;20,00;25,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "7002;yugioh_mams-en051;Red-Eyes Black Dragon;8;15,00;18,00;EN;NM - Quase nova;Rara Secreta;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-08.csv", cat_csv).json()["colecao_id"]
    itens = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    item_dm = itens["yugioh_mams-en050"]
    item_re = itens["yugioh_mams-en051"]

    # Conciliação para gravar idestoque_myp no item_dm e quantidade=1 no item_re
    client.post(
        "/api/importar/estoque/aplicar",
        json={
            "colecao_id": col_id,
            "itens": [
                {
                    "acao": "atualizar_local",
                    "estoque_item_id": item_dm["id"],
                    "idestoque_myp": "998877",
                    "idproduto": "7001",
                    "codigo": "yugioh_mams-en050",
                    "nome": "Dark Magician",
                    "idioma": "PT",
                    "qualidade": "NM - Quase nova",
                    "raridade": "Ultra Rara",
                    "status": "Vender",
                    "quantidade": 3,
                    "preco_centavos": 1000,
                },
                {
                    "acao": "atualizar_local",
                    "estoque_item_id": item_re["id"],
                    "idestoque_myp": "",
                    "idproduto": "7002",
                    "codigo": "yugioh_mams-en051",
                    "nome": "Red-Eyes Black Dragon",
                    "idioma": "EN",
                    "qualidade": "NM - Quase nova",
                    "raridade": "Rara Secreta",
                    "status": "Vender",
                    "quantidade": 1,
                    "preco_centavos": 1000,
                },
            ],
        },
    )

    cli = client.post(
        "/api/clientes",
        json={"nome": "João Silva", "apelido_myp": "joao_duelista", "cidade": "São Paulo - SP"},
    ).json()

    payload_myp = {
        "schema": "controle_ygo_pedido_myp_v1",
        "pedido_id": "698963",
        "data": "2026-12-08",
        "status_pagamento": "PAGO",
        "comprador": {
            "nome": "João Silva",
            "apelido_myp": "JOAO_DUELISTA",
            "cidade": "São Paulo - SP",
        },
        "valores": {
            "subtotal_centavos": 2000,
            "frete_recebido_centavos": 3240,
            "frete_modalidade": "PAC",
            "taxa_myp_centavos": 140,
            "taxa_pct": 7.0,
            "liquido_myp_centavos": 5100,
        },
        "itens": [
            {
                "idestoque_myp": "998877",
                "idproduto": "7001",
                "codigo": "MAMS-EN050",
                "nome": "Dark Magician",
                "idioma": "PT",
                "raridade": "Ultra Rara",
                "qualidade": "NM - Quase nova",
                "quantidade": 1,
                "preco_unitario_centavos": 1000,
                "total_centavos": 1000,
            },
            {
                "idestoque_myp": "",
                "idproduto": "7002",
                "codigo": "MAMS-EN051",
                "nome": "Red-Eyes Black Dragon",
                "idioma": "EN",
                "raridade": "Rara Secreta",
                "qualidade": "NM - Quase nova",
                "quantidade": 2,
                "preco_unitario_centavos": 1000,
                "total_centavos": 2000,
            },
            {
                "idestoque_myp": "111222",
                "idproduto": "9999",
                "codigo": "LOB-001",
                "nome": "Blue-Eyes White Dragon",
                "idioma": "EN",
                "raridade": "Ultra Rara",
                "qualidade": "NM",
                "quantidade": 1,
                "preco_unitario_centavos": 5000,
                "total_centavos": 5000,
            },
        ],
    }

    r1 = client.post("/api/vendas/importar-pedido-myp", json=payload_myp)
    assert r1.status_code == 200
    res = r1.json()

    assert res["duplicado"] is False
    assert res["venda_existente_id"] is None
    assert res["cliente_match"]["id"] == cli["id"]
    assert res["observacao_sugerida"] == "Pedido MYP #698963 | Frete: PAC"

    assert len(res["itens"]) == 3
    # Item 1: match nível 1 (idestoque_myp)
    assert res["itens"][0]["status_match"] == "EXATO"
    assert res["itens"][0]["match_nivel"] == "ID_ESTOQUE_MYP"
    assert res["itens"][0]["estoque_item"]["id"] == item_dm["id"]

    # Item 2: match nível 2 (idproduto + variante), mas pede 2 e só tem 1 -> ESTOQUE_INSUFICIENTE
    assert res["itens"][1]["status_match"] == "ESTOQUE_INSUFICIENTE"
    assert res["itens"][1]["match_nivel"] == "ID_PRODUTO_VARIANTE"
    assert res["itens"][1]["estoque_item"]["id"] == item_re["id"]
    assert res["itens"][1]["estoque_item"]["quantidade"] == 1

    # Item 3: não encontrado
    assert res["itens"][2]["status_match"] == "NAO_ENCONTRADO"
    assert res["itens"][2]["estoque_item"] is None

    # Grava venda com subtotal=2000, frete=3240, taxa=140 -> liquido=5100
    v_resp = client.post(
        "/api/vendas",
        json={
            "data": res["data"],
            "canal": "MYP",
            "cliente_id": res["cliente_match"]["id"],
            "forma_pagamento": "SALDO_MYP",
            "status_pagamento": res["status_pagamento"],
            "taxa_myp_centavos": res["valores"]["taxa_myp_centavos"],
            "frete_recebido_centavos": res["valores"]["frete_recebido_centavos"],
            "observacao": res["observacao_sugerida"],
            "marcar_pendente_myp": False,
            "itens": [{"estoque_item_id": item_dm["id"], "quantidade": 2, "preco_unitario_centavos": 1000}],
        },
    )
    assert v_resp.status_code == 200
    venda = v_resp.json()
    assert venda["liquido_centavos"] == 5100

    # Re-importar o mesmo pedido deve detectar duplicidade
    r2 = client.post("/api/vendas/importar-pedido-myp", json=payload_myp)
    assert r2.status_code == 200
    res2 = r2.json()
    assert res2["duplicado"] is True
    assert res2["venda_existente_id"] == venda["id"]


def test_entrada_estoque_em_transicao_e_invariante_observacao(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "8101;yugioh_aged-en001;Kuriboh;5;5,00;6,00;PT;NM - Quase nova;Comum;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_AGED_2026-12-07.csv", cat_csv).json()["colecao_id"]
    item = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert item["quantidade"] == 0
    assert (item.get("entrada_estoque_em") or "") == ""

    # Transição 0 -> 2 deve preencher entrada_estoque_em
    p1 = client.patch(f"/api/estoque/{item['id']}", json={"quantidade": 2, "preco_venda_centavos": 500})
    assert p1.status_code == 200
    d1 = p1.json()
    entrada_inicial = d1["entrada_estoque_em"]
    assert entrada_inicial != ""
    assert d1["sincronizado_myp"] == 0

    # Marcar sincronizado para validar invariante completa ao editar observacao
    client.post(f"/api/colecoes/{col_id}/marcar-sincronizado")

    p2 = client.patch(f"/api/estoque/{item['id']}", json={"observacao": "P1 | topo"})
    assert p2.status_code == 200
    d2 = p2.json()
    assert d2["entrada_estoque_em"] == entrada_inicial
    assert d2["sincronizado_myp"] == 1


def test_dashboard_insights_alertas_faixas_aging_e_serie_mensal(client):
    hoje = date.today()
    data_antiga_100d = (hoje - timedelta(days=100)).isoformat()
    cotacao_antiga_45d = (hoje - timedelta(days=45)).isoformat()
    data_hoje = hoje.isoformat()
    mes_atual = hoje.strftime("%Y-%m")

    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "9001;yugioh_ins-en001;Carta Alto;5;40,00;45,00;PT;NM;Ultra Rara;Vender;;",
        "9002;yugioh_ins-en002;Carta Medio Alto;5;20,00;22,00;PT;NM;Super Rara;Vender;;",
        "9003;yugioh_ins-en003;Carta Medio Baixo;5;5,00;6,00;PT;NM;Rara;Vender;;",
        "9004;yugioh_ins-en004;Carta Bulk;5;1,00;1,50;PT;NM;Comum;Vender;;",
        "9005;yugioh_ins-en005;Carta Sem Preco;5;2,00;3,00;PT;NM;Comum;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_INS_2026-12-01.csv", cat_csv).json()["colecao_id"]
    itens = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}

    # Alto (>3000): 2 x 3500 = 7000 (também abaixo de 4000 -> -12.5%, dispara radar_abaixo)
    client.patch(f"/api/estoque/{itens['yugioh_ins-en001']['id']}", json={"quantidade": 2, "preco_venda_centavos": 3500, "observacao": "P1"})
    # Medio Alto (1001..3000): 1 x 2000 = 2000
    client.patch(f"/api/estoque/{itens['yugioh_ins-en002']['id']}", json={"quantidade": 1, "preco_venda_centavos": 2000, "observacao": "P1"})
    # Medio Baixo (201..1000): 3 x 500 = 1500
    client.patch(f"/api/estoque/{itens['yugioh_ins-en003']['id']}", json={"quantidade": 3, "preco_venda_centavos": 500, "observacao": "CX-INS"})
    # Bulk (1..200): 4 x 100 = 400
    client.patch(f"/api/estoque/{itens['yugioh_ins-en004']['id']}", json={"quantidade": 4, "preco_venda_centavos": 100, "observacao": "BLK"})
    # Sem preço e sem pasta: 2 unid
    client.patch(f"/api/estoque/{itens['yugioh_ins-en005']['id']}", json={"quantidade": 2})

    # Força 1 coleção com cotação > 30d e 1 item com entrada_estoque_em > 90d
    with database.get_conn() as conn:
        conn.execute("UPDATE colecoes SET ultima_cotacao_em = ? WHERE id = ?", (cotacao_antiga_45d, col_id))
        conn.execute(
            "UPDATE estoque_itens SET entrada_estoque_em = ? WHERE id = ?",
            (data_antiga_100d, itens["yugioh_ins-en002"]["id"]),
        )

    # 1 venda (1 unid da Carta Alto a 3500) + 1 compra (1200) + 1 despesa (300) no mês atual
    v_resp = client.post(
        "/api/vendas",
        json={
            "data": data_hoje,
            "canal": "PRESENCIAL",
            "comprador": "Cliente Insights",
            "itens": [{"estoque_item_id": itens["yugioh_ins-en001"]["id"], "quantidade": 1, "preco_unitario_centavos": 3500}],
        },
    )
    assert v_resp.status_code == 200
    assert client.post("/api/compras", json={"data": data_hoje, "tipo": "LOTE", "descricao": "Lote teste", "valor_total_centavos": 1200}).status_code == 200
    assert client.post("/api/despesas", json={"data": data_hoje, "categoria": "Embalagem", "descricao": "Sleeves", "valor_centavos": 300}).status_code == 200

    resp = client.get("/api/dashboard/insights?meses=6&dias_defasagem=30")
    assert resp.status_code == 200
    ins = resp.json()

    # Fila de ação
    alertas = ins["alertas"]
    assert alertas["radar_abaixo"] == 1
    assert alertas["sem_preco"] == 1
    assert alertas["sem_pasta"] == 1
    assert alertas["pendentes_myp"] == 5
    assert alertas["colecoes_cotacao_antiga"]["total"] == 1
    assert alertas["colecoes_cotacao_antiga"]["colecoes"][0]["id"] == col_id

    # Faixas de capital (Carta Alto ficou com 1 unid * 3500 após a venda)
    faixas = {f["chave"]: f for f in ins["faixas_preco"]}
    assert faixas["alto"]["valor_centavos"] == 3500
    assert faixas["medio_alto"]["valor_centavos"] == 2000
    assert faixas["medio_baixo"]["valor_centavos"] == 1500
    assert faixas["bulk"]["valor_centavos"] == 400
    assert faixas["sem_preco"]["unidades"] == 2
    assert sum(f["valor_centavos"] for f in ins["faixas_preco"]) == 7400

    # Aging: Carta Medio Alto tem entrada_estoque_em há 100 dias (> 90)
    aging = {a["chave"]: a for a in ins["aging"]}
    assert aging["90_mais"]["skus"] == 1
    assert aging["90_mais"]["unidades"] == 1
    assert aging["90_mais"]["valor_centavos"] == 2000

    # Série mensal contínua de 6 meses (5 vazios com 0 + mês atual com venda/saída)
    serie = ins["serie_mensal"]
    assert len(serie) == 6
    assert serie[-1]["mes"] == mes_atual
    assert serie[-1]["faturamento_bruto_centavos"] == 3500
    assert serie[-1]["saidas_centavos"] == 1500
    assert serie[-1]["liquido_caixa_centavos"] == 2000
    assert all(
        m["faturamento_bruto_centavos"] == 0 and m["saidas_centavos"] == 0 and m["liquido_caixa_centavos"] == 0
        for m in serie[:-1]
    )


def test_ativos_svg_charts_offline(client):
    resp = client.get("/static/js/svg_charts.js")
    assert resp.status_code == 200
    assert "http://" not in resp.text
    assert "https://" not in resp.text


def test_prorrogar_e_editar_itens_reserva(client):
    from datetime import date, timedelta

    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "8001;yugioh_mams-en080;Ash Blossom;10;15,00;20,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "8002;yugioh_mams-en081;Infinite Impermanence;10;12,00;15,00;PT;NM - Quase nova;Super Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-15.csv", cat_csv).json()["colecao_id"]
    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    it1, it2 = itens[0], itens[1]
    client.patch(f"/api/estoque/{it1['id']}", json={"quantidade": 3, "preco_venda_centavos": 1500})
    client.patch(f"/api/estoque/{it2['id']}", json={"quantidade": 3, "preco_venda_centavos": 1200})

    hoje = date.today()
    val_inicial = (hoje + timedelta(days=2)).isoformat()
    r_res = client.post(
        "/api/reservas",
        json={
            "valido_ate": val_inicial,
            "comprador": "Cliente Teste",
            "observacao": "Segurar até sexta",
            "itens": [
                {"estoque_item_id": it1["id"], "quantidade": 1, "preco_unitario_centavos": 1500},
                {"estoque_item_id": it2["id"], "quantidade": 1, "preco_unitario_centavos": 1200},
            ],
        },
    )
    assert r_res.status_code == 200
    res_id = r_res.json()["id"]

    # Prorrogar +3 dias
    r_pror = client.patch(f"/api/reservas/{res_id}", json={"estender_dias": 3})
    assert r_pror.status_code == 200
    assert r_pror.json()["valido_ate"] == (hoje + timedelta(days=5)).isoformat()

    # Editar itens da reserva ativa
    r_edit = client.patch(
        f"/api/reservas/{res_id}",
        json={
            "observacao": "Atualizada",
            "itens": [{"estoque_item_id": it1["id"], "quantidade": 2, "preco_unitario_centavos": 1500}],
        },
    )
    assert r_edit.status_code == 200
    lista_res = client.get("/api/reservas?status=ATIVA").json()
    alvo = next(x for x in lista_res if x["id"] == res_id)
    assert alvo["qtd_cartas"] == 2
    assert len(alvo["itens"]) == 1

    # Cancelar e garantir HTTP 400 ao tentar editar itens
    client.patch(f"/api/reservas/{res_id}", json={"status": "CANCELADA"})
    r_bloq = client.patch(
        f"/api/reservas/{res_id}",
        json={"itens": [{"estoque_item_id": it1["id"], "quantidade": 1, "preco_unitario_centavos": 1500}]},
    )
    assert r_bloq.status_code == 400


def test_desempate_por_preco_myp_diff_e_pedido_myp(client):
    from services.myp_diff import gerar_diff_estoque_myp
    from services.pedido_myp import resolver_pedido_myp
    from schemas import PedidoMypImportIn

    col_id, item1, _ = _setup_colecao_e_itens(client)
    # item1 tem preco 2500; criamos linha irmã com mesma variante e preco 2501
    client.patch(f"/api/estoque/{item1['id']}", json={"preco_venda_centavos": 1000})
    item2_id = client.post(
        "/api/estoque",
        json={
            "catalogo_id": item1["catalogo_id"],
            "idioma": item1["idioma"],
            "qualidade": item1["qualidade"],
            "raridade": item1["raridade"],
            "status": item1["status"],
            "quantidade": 2,
            "preco_venda_centavos": 1001,
            "observacao": "Pasta 2",
        },
    ).json()["id"]

    with database.get_conn() as conn:
        diff = gerar_diff_estoque_myp(
            conn,
            col_id,
            "MAMS",
            [
                {
                    "idestoque": "",
                    "idproduto": "7001",
                    "codigo": "yugioh_mams-en050",
                    "nome": "Dark Magician",
                    "idioma": "PT",
                    "qualidade": "NM - Quase nova",
                    "raridade": "Ultra Rara",
                    "status": "Vender",
                    "quantidade_cadastrada": "2",
                    "preco_cadastrado": "10,01",
                }
            ],
        )
        assert diff["diffs"][0]["estoque_item_id"] == item2_id

        payload = PedidoMypImportIn(
            pedido_id="555111",
            data="2026-12-17",
            itens=[
                {
                    "idestoque_myp": "",
                    "idproduto": "7001",
                    "codigo": "yugioh_mams-en050",
                    "nome": "Dark Magician",
                    "idioma": "PT",
                    "raridade": "Ultra Rara",
                    "qualidade": "NM - Quase nova",
                    "quantidade": 1,
                    "preco_unitario_centavos": 1001,
                    "total_centavos": 1001,
                }
            ],
        )
        res = resolver_pedido_myp(conn, payload)
        assert res["itens"][0]["estoque_item"]["id"] == item2_id


def test_userscript_v19_parser_pedido_myp_ygo23b():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    userscript = (root / "userscripts" / "myp_assistido.user.js").read_text(encoding="utf-8")

    assert "#comprador-box" in userscript
    assert "comprador-cpfusuario" in userscript
    assert "#status-box" in userscript
    assert "icone-copiar-rastreio" in userscript
    assert ".carrinho-subtotal-valor" in userscript
    assert "voc[eê]\\s+recebe" in userscript
    assert ".carrinho-item-status" in userscript
    assert "1st|unlimited|limited" in userscript
