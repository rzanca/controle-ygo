def _upload_csv(client, filename: str, content: str, colecao_id: str = ""):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": colecao_id, "colecao_slug_manual": ""},
    )


def test_fluxo_catalogo_yugipedia_p1_e_precificacao(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "1001;yugioh_mams-en001;Blue-Eyes White Dragon;10;40,00;54,00;PT;NM - Quase nova;10000 Secret Rare;Vender;;",
        "1002;yugioh_mams-en001p1;Blue-Eyes White Dragon (Extended Art);2;700,00;1200,00;PT;NM - Quase nova;10000 Secret Rare;Vender;;",
    ])
    r = _upload_csv(client, "mypcards_Magnificent_Maestros_2026-12-07.csv", cat_csv)
    assert r.status_code == 200
    col_id = r.json()["colecao_id"]

    op_csv = "\r\n".join([
        "idiomas;qualidades;raridades;status",
        "PT;NM - Quase nova;Ultra Rara;Vender",
        "EN;SP - Pouco jogada;Starlight Rare;Exibir",
        ";;Rara Secreta;",
    ])
    assert _upload_csv(client, "mypcards_Magnificent_Maestros_opcoes_2026-12-07.csv", op_csv, str(col_id)).status_code == 200

    yugi_csv = "\r\n".join([
        "yugipedia_card_number;name;rarities",
        "MAMS-EN001;Blue-Eyes White Dragon;Ultra Rare",
        "MAMS-EN001;Blue-Eyes White Dragon (extended art);Ultra Rare|Starlight Rare|Grand Master Rare",
    ])
    prev = _upload_csv(client, "yugipedia_Magnificent_Maestros_2026-12-07.csv", yugi_csv, str(col_id))
    assert prev.status_code == 200
    body = prev.json()
    assert body["tipo"] == "YUGIPEDIA_PREVIEW"
    assert "Grand Master Rare" in body["raridades_nao_mapeadas"]

    por_cod = {it["codigo_myp"]: it for it in body["itens"]}
    assert por_cod["yugioh_mams-en001"]["raridades_mapeadas"] == ["Ultra Rara"]
    assert por_cod["yugioh_mams-en001p1"]["raridades_mapeadas"] == ["Ultra Rara", "Starlight Rare", "Grand Master Rare"]

    ap = client.post(
        "/api/importar/yugipedia/aplicar",
        json={
            "colecao_id": col_id,
            "itens": [
                {
                    "catalogo_id": it["catalogo_id"],
                    "raridade_padrao": it["raridade_padrao"],
                    "raridades_possiveis": it["raridades_mapeadas"],
                    "atualizar_linhas_estoque": True,
                }
                for it in body["itens"]
            ],
        },
    )
    assert ap.status_code == 200
    assert ap.json()["linhas_atualizadas"] == 2

    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    normal = next(x for x in itens if x["codigo"] == "yugioh_mams-en001")
    assert normal["raridade"] == "Ultra Rara"

    client.patch(f"/api/estoque/{normal['id']}", json={"quantidade": 2})
    prec = client.post(
        f"/api/colecoes/{col_id}/precificar-lote",
        json={"base": "min", "percentual": 10, "piso_centavos": 50, "arredondamento_centavos": 50, "escopo": "sem_preco"},
    )
    assert prec.json()["atualizados"] == 1

    client.post(f"/api/colecoes/{col_id}/marcar-sincronizado")
    upd = client.patch(f"/api/estoque/{normal['id']}", json={"observacao": "Pasta 1"}).json()
    assert upd["sincronizado_myp"] == 1
    assert upd["preco_venda_centavos"] == 4400


def test_diff_4_niveis_e_log_sync_parcial(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "2001;yugioh_mams-en046;Witchcrafter Terracottan;5;3,50;5,00;EN;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-07.csv", cat_csv).json()["colecao_id"]
    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    var1 = itens[0]

    client.patch(f"/api/estoque/{var1['id']}", json={"quantidade": 1, "preco_venda_centavos": 350})
    var2_id = client.post(
        "/api/estoque",
        json={
            "catalogo_id": var1["catalogo_id"],
            "idioma": "PT",
            "qualidade": "NM - Quase nova",
            "raridade": "Rara Secreta",
            "status": "Vender",
            "quantidade": 1,
            "preco_venda_centavos": 500,
        },
    ).json()["id"]

    log_csv = "\r\n".join([
        "item_id_local;idestoque_final;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade;preco;acao;sync_resultado;detalhe",
        f"{var1['id']};EST-901;2001;yugioh_mams-en046;Witchcrafter;EN;NM - Quase nova;Ultra Rara;Vender;1;3,50;ATUALIZAR;OK;Salvo",
        f"{var2_id};;2001;yugioh_mams-en046;Witchcrafter;PT;NM - Quase nova;Rara Secreta;Vender;1;5,00;ATUALIZAR;BLOQUEADO_OUTRA_VARIANTE_NA_TELA;Bloqueado",
    ])
    r_log = _upload_csv(client, "log_sync_myp_MAMS_2026-12-07_100000.csv", log_csv, str(col_id))
    assert r_log.status_code == 200
    assert r_log.json()["total_ok"] == 1
    assert r_log.json()["total_pendentes"] == 1

    est_csv = "\r\n".join([
        "idestoque;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade_cadastrada;preco_cadastrado;min_preco_tela;med_preco_tela",
        "EST-901;2001;yugioh_mams-en046;Witchcrafter;PT;NM - Quase nova;Rara Secreta;Vender;1;5,00;3,50;5,00",
        "EST-999;2001;yugioh_mams-en046;Witchcrafter;EN;NM - Quase nova;Ultra Rara;Vender;1;3,50;3,50;5,00",
    ])
    r_diff = _upload_csv(client, "mypcards_MAMS_estoque_2026-12-07.csv", est_csv, str(col_id))
    diffs = r_diff.json()["diffs"]
    assert len(diffs) == 2
    assert all(d["status_diff"] == "IGUAL" for d in diffs)


def test_venda_cliente_desconto_estorno_e_dashboard(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "3001;yugioh_mams-en002;Deep-Eyes White Dragon;4;80,00;100,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-07.csv", cat_csv).json()["colecao_id"]
    item = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    client.patch(f"/api/estoque/{item['id']}", json={"quantidade": 3, "preco_venda_centavos": 8900})

    cli = client.post("/api/clientes", json={"nome": "Ryan", "cidade": "Tucunduva"}).json()

    v = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-07",
            "canal": "PRESENCIAL",
            "cliente_id": cli["id"],
            "desconto_centavos": 800,
            "forma_pagamento": "CONTA_TROCA",
            "status_pagamento": "PENDENTE",
            "observacao": "Descontar conta",
            "itens": [{"estoque_item_id": item["id"], "quantidade": 2, "preco_unitario_centavos": 8900}],
        },
    ).json()
    assert v["liquido_centavos"] == 17000

    dash = client.get("/api/dashboard?mes=2026-12").json()
    assert dash["vendas"]["bruto_total"] == 17000
    assert dash["vendas"]["a_receber"] == 17000

    busca = client.get("/api/vendas?q=Ryan&status_pagamento=PENDENTE").json()
    assert busca["resumo"]["qtd_vendas"] == 1

    client.delete(f"/api/vendas/{v['id']}")
    item_depois = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert item_depois["quantidade"] == 3


def test_preset_transicao_zero_para_n_consolidado(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "4001;yugioh_wisu-en001;Vanquish Soul Razen;8;15,00;20,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_WISU_2026-12-15.csv", cat_csv).json()["colecao_id"]
    item = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    assert item["quantidade"] == 0
    assert item["sincronizado_myp"] == 1

    resp = client.patch(
        f"/api/estoque/{item['id']}",
        json={
            "quantidade": 2,
            "idioma": "EN",
            "qualidade": "SP - Pouco jogada",
            "status": "Exibir",
            "observacao": "CX-WISU",
            "preco_venda_centavos": 1500,
        },
    )
    assert resp.status_code == 200
    upd = resp.json()
    assert upd["quantidade"] == 2
    assert upd["idioma"] == "EN"
    assert upd["qualidade"] == "SP - Pouco jogada"
    assert upd["status"] == "Exibir"
    assert upd["observacao"] == "CX-WISU"
    assert upd["preco_venda_centavos"] == 1500
    assert upd["sincronizado_myp"] == 0
