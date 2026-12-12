import csv
import io


def _upload_csv(client, filename: str, content: str, colecao_id: str = ""):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": colecao_id, "colecao_slug_manual": ""},
    )


def _parse_csv_response(resp) -> list[dict[str, str]]:
    texto = resp.content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(texto), delimiter=";"))


def test_exportacao_myp_atualizar_sem_preco_zerar_e_log(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "4001;yugioh_mams-en010;Card A;5;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "4002;yugioh_mams-en011;Card B;5;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
        "4003;yugioh_mams-en012;Card C;5;10,00;12,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-07.csv", cat_csv).json()["colecao_id"]
    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    by_cod = {it["codigo"]: it for it in itens}

    # Nenhum item elegível inicialmente (todos qtd=0, ja_no_myp=0) -> 400
    assert client.get(f"/api/colecoes/{col_id}/exportar-myp?modo=pendentes").status_code == 400

    # Card A: qtd > 0, mas sem preço -> NÃO sai na exportação, logo ainda retorna 400
    client.patch(f"/api/estoque/{by_cod['yugioh_mams-en010']['id']}", json={"quantidade": 2})
    assert client.get(f"/api/colecoes/{col_id}/exportar-myp?modo=pendentes").status_code == 400

    # Card A recebe preço 1250 centavos (12,50) -> sai como ATUALIZAR
    client.patch(f"/api/estoque/{by_cod['yugioh_mams-en010']['id']}", json={"preco_venda_centavos": 1250})

    # Card B: colocado como ja_no_myp=1 via log OK, depois zerado -> sai como ZERAR
    client.patch(
        f"/api/estoque/{by_cod['yugioh_mams-en011']['id']}",
        json={"quantidade": 1, "preco_venda_centavos": 1000},
    )
    log_setup = "\r\n".join([
        "item_id_local;idestoque_final;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade;preco;acao;sync_resultado;detalhe",
        f"{by_cod['yugioh_mams-en011']['id']};EST-B1;4002;yugioh_mams-en011;Card B;PT;NM - Quase nova;Ultra Rara;Vender;1;10,00;ATUALIZAR;OK;Salvo",
    ])
    assert _upload_csv(client, "log_sync_myp_MAMS_2026-12-07_090000.csv", log_setup, str(col_id)).status_code == 200
    client.patch(f"/api/estoque/{by_cod['yugioh_mams-en011']['id']}", json={"quantidade": 0})

    # Card C: quantidade=0 e ja_no_myp=0 -> NÃO sai como ZERAR
    resp_exp = client.get(f"/api/colecoes/{col_id}/exportar-myp?modo=pendentes")
    assert resp_exp.status_code == 200
    assert resp_exp.content.startswith(b"\xef\xbb\xbf")

    rows = _parse_csv_response(resp_exp)
    por_cod_exp = {r["codigo"]: r for r in rows}
    assert set(por_cod_exp.keys()) == {"yugioh_mams-en010", "yugioh_mams-en011"}

    row_a = por_cod_exp["yugioh_mams-en010"]
    assert row_a["acao"] == "ATUALIZAR"
    assert row_a["item_id_local"] == str(by_cod["yugioh_mams-en010"]["id"])
    assert row_a["preco"] == "12,50"
    assert row_a["quantidade"] == "2"

    row_b = por_cod_exp["yugioh_mams-en011"]
    assert row_b["acao"] == "ZERAR"
    assert row_b["quantidade"] == "0"
    assert row_b["preco"] == ""

    # Log de confirmação com acao=ZERAR e sync_resultado=OK limpa idestoque_myp, ja_no_myp=0, sincronizado_myp=1
    log_zerar = "\r\n".join([
        "item_id_local;idestoque_final;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade;preco;acao;sync_resultado;detalhe",
        f"{by_cod['yugioh_mams-en011']['id']};EST-B1;4002;yugioh_mams-en011;Card B;PT;NM - Quase nova;Ultra Rara;Vender;0;;ZERAR;OK;Zerado",
    ])
    r_log = _upload_csv(client, "log_sync_myp_MAMS_2026-12-07_091000.csv", log_zerar, str(col_id))
    assert r_log.status_code == 200
    assert r_log.json()["total_ok"] == 1
    assert r_log.json()["total_falhas"] == 0
    assert r_log.json()["total_pendentes"] == 0

    itens_pos = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}
    item_b_pos = itens_pos["yugioh_mams-en011"]
    assert item_b_pos["idestoque_myp"] == ""
    assert item_b_pos["ja_no_myp"] == 0
    assert item_b_pos["sincronizado_myp"] == 1

    logs = client.get("/api/sync-logs").json()
    assert len(logs) >= 1
    ultimo = logs[0]
    assert ultimo["total_ok"] == 1
    assert ultimo["total_falhas"] == 0
    assert ultimo["total_pendentes"] == 0


def test_aplicar_conciliacao_4_acoes(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "5001;yugioh_mams-en020;Atualizar Local Card;3;5,00;6,00;PT;NM - Quase nova;Rara;Vender;;",
        "5002;yugioh_mams-en021;Vincular ID Card;3;5,00;6,00;PT;NM - Quase nova;Rara;Vender;;",
        "5003;yugioh_mams-en022;Zerar Local Card;3;5,00;6,00;PT;NM - Quase nova;Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-07.csv", cat_csv).json()["colecao_id"]
    itens = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}

    # Prepara o item de zerar_local com quantidade > 0 e idestoque_myp preenchido
    client.patch(
        f"/api/estoque/{itens['yugioh_mams-en022']['id']}",
        json={"quantidade": 3, "preco_venda_centavos": 700},
    )

    payload = {
        "colecao_id": col_id,
        "itens": [
            {
                "acao": "criar",
                "idestoque_myp": "EST-NEW-1",
                "idproduto": "5099",
                "codigo": "yugioh_mams-en099",
                "nome": "Carta Nova Conciliacao",
                "idioma": "EN",
                "qualidade": "NM - Quase nova",
                "raridade": "Ultra Rara",
                "status": "Vender",
                "quantidade": 4,
                "preco_centavos": 1590,
                "min_preco_centavos": 1400,
                "med_preco_centavos": 1800,
            },
            {
                "acao": "atualizar_local",
                "estoque_item_id": itens["yugioh_mams-en020"]["id"],
                "idestoque_myp": "EST-UPD-1",
                "idioma": "EN",
                "qualidade": "SP - Pouco jogada",
                "raridade": "Rara Secreta",
                "status": "Vender",
                "quantidade": 2,
                "preco_centavos": 990,
            },
            {
                "acao": "vincular_id",
                "estoque_item_id": itens["yugioh_mams-en021"]["id"],
                "idestoque_myp": "EST-LINK-1",
            },
            {
                "acao": "zerar_local",
                "estoque_item_id": itens["yugioh_mams-en022"]["id"],
            },
        ],
    }

    r = client.post("/api/importar/estoque/aplicar", json=payload)
    assert r.status_code == 200
    assert r.json()["aplicados"] == 4

    pos = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}

    criado = pos["yugioh_mams-en099"]
    assert criado["idestoque_myp"] == "EST-NEW-1"
    assert criado["quantidade"] == 4
    assert criado["preco_venda_centavos"] == 1590
    assert criado["ja_no_myp"] == 1
    assert criado["sincronizado_myp"] == 1

    atualizado = pos["yugioh_mams-en020"]
    assert atualizado["idestoque_myp"] == "EST-UPD-1"
    assert atualizado["idioma"] == "EN"
    assert atualizado["qualidade"] == "SP - Pouco jogada"
    assert atualizado["raridade"] == "Rara Secreta"
    assert atualizado["quantidade"] == 2
    assert atualizado["preco_venda_centavos"] == 990
    assert atualizado["ja_no_myp"] == 1
    assert atualizado["sincronizado_myp"] == 1

    vinculado = pos["yugioh_mams-en021"]
    assert vinculado["idestoque_myp"] == "EST-LINK-1"
    assert vinculado["ja_no_myp"] == 1
    assert vinculado["sincronizado_myp"] == 1

    zerado = pos["yugioh_mams-en022"]
    assert zerado["quantidade"] == 0
    assert zerado["idestoque_myp"] == ""
    assert zerado["ja_no_myp"] == 0
    assert zerado["sincronizado_myp"] == 1


def test_trava_variante_base_e_csv_invalido(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "6001;yugioh_mams-en030;Base Variant Card;5;4,00;5,00;PT;NM - Quase nova;Comum;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-07.csv", cat_csv).json()["colecao_id"]
    base = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]

    # Tentar deletar única linha base -> 400
    assert client.delete(f"/api/estoque/{base['id']}").status_code == 400

    # Criar 2ª variante -> deletar variante extra retorna 200 e mantém base
    var2 = client.post(
        "/api/estoque",
        json={
            "catalogo_id": base["catalogo_id"],
            "idioma": "EN",
            "qualidade": "NM - Quase nova",
            "raridade": "Ultra Rara",
            "status": "Vender",
            "quantidade": 1,
            "preco_venda_centavos": 800,
        },
    ).json()
    assert client.delete(f"/api/estoque/{var2['id']}").status_code == 200

    restantes = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    assert len(restantes) == 1
    assert restantes[0]["id"] == base["id"]

    # CSV com cabeçalho não reconhecido -> 400
    invalido = "foo;bar;baz\r\n1;2;3"
    assert _upload_csv(client, "desconhecido.csv", invalido).status_code == 400


def test_yugipedia_wisu_p1_sem_linha_separada_e_fantasma_myp(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "7001;yugioh_wisu-en001;Xeno Meteossauro / Xeno Meteorus;50;10,00;15,00;PT;NM - Quase nova;10000 Secret Rare;Vender;;",
        "7002;yugioh_wisu-en001p1;Xeno Meteossauro / Xeno Meteorus;0;0,00;0,00;PT;NM - Quase nova;10000 Secret Rare;Vender;;",
        "7003;yugioh_wisu-en002;Carta Recem Lancada;0;0,00;0,00;PT;NM - Quase nova;10000 Secret Rare;Vender;;",
        "7004;yugioh_wisu-en002p1;Carta Recem Lancada;0;0,00;0,00;PT;NM - Quase nova;10000 Secret Rare;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_Wild_Survivors_2026-12-08.csv", cat_csv).json()["colecao_id"]

    op_csv = "\r\n".join([
        "idiomas;qualidades;raridades;status",
        "PT;NM - Quase nova;Super Rara;Vender",
        "EN;SP - Pouco jogada;Collector's Rare;Exibir",
    ])
    assert _upload_csv(client, "mypcards_Wild_Survivors_opcoes_2026-12-08.csv", op_csv, str(col_id)).status_code == 200

    yugi_csv = "\r\n".join([
        "yugipedia_card_number;name;rarities",
        "WISU-EN001;Xeno Meteorus;Super Rare|Collector's Rare",
        "WISU-EN002;New Release Card;Super Rare|Collector's Rare",
    ])
    r = _upload_csv(client, "yugipedia_Wild_Survivors_2026-12-08.csv", yugi_csv, str(col_id))
    assert r.status_code == 200
    body = r.json()
    por_cod = {it["codigo_myp"]: it for it in body["itens"]}

    en001 = por_cod["yugioh_wisu-en001"]
    assert en001["status"] == "OK"
    assert en001["raridade_padrao"] == "Super Rara"
    assert en001["fantasma_myp"] is False
    assert en001["qtd_mercado"] == 50

    en001p1 = por_cod["yugioh_wisu-en001p1"]
    assert en001p1["status"] == "ATENCAO"
    assert en001p1["raridades_mapeadas"] == ["Super Rara", "Collector's Rare"]
    assert en001p1["raridade_padrao"] == "Collector's Rare"
    assert en001p1["fantasma_myp"] is True
    assert en001p1["qtd_mercado"] == 0
    assert en001p1["aplicar_sugerido"] is False

    # Set recém-lançado (base e P1 com qtd_mercado=0) -> fantasma_myp deve ser False
    en002p1 = por_cod["yugioh_wisu-en002p1"]
    assert en002p1["status"] == "ATENCAO"
    assert en002p1["fantasma_myp"] is False
    assert en002p1["aplicar_sugerido"] is True


def test_importar_lote_fora_de_ordem_e_csv_invalido(client):
    yugi_csv = "\r\n".join([
        "yugipedia_card_number;name;rarities",
        "WISU-EN001;Xeno Meteorus;Super Rare|Collector's Rare",
    ])
    op_csv = "\r\n".join([
        "idiomas;qualidades;raridades;status",
        "PT;NM - Quase nova;Super Rara;Vender",
        "EN;SP - Pouco jogada;Collector's Rare;Exibir",
    ])
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "8001;yugioh_wisu-en001;Xeno Meteossauro;30;12,00;15,00;PT;NM - Quase nova;10000 Secret Rare;Vender;;",
    ])

    resp = client.post(
        "/api/importar/lote",
        files=[
            ("files", ("yugipedia_Wild_Survivors.csv", yugi_csv.encode("utf-8-sig"), "text/csv")),
            ("files", ("mypcards_Wild_Survivors_opcoes.csv", op_csv.encode("utf-8-sig"), "text/csv")),
            ("files", ("mypcards_Wild_Survivors_Sobreviventes_Selvagens.csv", cat_csv.encode("utf-8-sig"), "text/csv")),
        ],
        data={"colecao_id_manual": "", "colecao_slug_manual": ""},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["tipo"] == "LOTE"
    assert body["colecao_id"] is not None
    assert [e["tipo"] for e in body["etapas"]] == ["CATALOGO", "OPCOES", "YUGIPEDIA"]
    assert body["yugipedia_preview"] is not None
    assert body["yugipedia_preview"]["colecao_id"] == body["colecao_id"]
    assert body["yugipedia_preview"]["itens"][0]["raridades_mapeadas"] == ["Super Rara", "Collector's Rare"]

    # Lote com CSV inválido deve retornar 400 citando o filename
    resp_err = client.post(
        "/api/importar/lote",
        files=[
            ("files", ("mypcards_Wild_Survivors_opcoes.csv", op_csv.encode("utf-8-sig"), "text/csv")),
            ("files", ("arquivo_quebrado.csv", b"col_x;col_y\r\n1;2", "text/csv")),
        ],
        data={"colecao_id_manual": "", "colecao_slug_manual": ""},
    )
    assert resp_err.status_code == 400
    assert "arquivo_quebrado.csv" in resp_err.json()["detail"]
