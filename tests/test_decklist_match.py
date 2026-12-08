from services.decklist_match import parsear_linhas_lista


def _upload_csv(client, filename: str, content: str):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": "", "colecao_slug_manual": ""},
    )


def test_parsear_linhas_lista_formatos_e_cabecalhos():
    texto = """
    #created by YGO Omega
    #main
    Main Deck:
    - 3x Ash Blossom & Joyous Spring
    • 2 x Called by the Grave
    2 MP24-EN017
    Dark Magician x3
    Blue-Eyes White Dragon x 2
    Infinite Impermanence (3)
    * Effect Veiler
    #extra
    Extra Deck:
    !side
    Side Deck:
    Monsters:
    Spells:
    Traps:
    14558127
    """
    linhas = parsear_linhas_lista(texto)
    assert len(linhas) == 8

    assert linhas[0]["qtd_pedida"] == 3 and linhas[0]["termo"] == "Ash Blossom & Joyous Spring" and linhas[0]["tipo"] == "NOME"
    assert linhas[1]["qtd_pedida"] == 2 and linhas[1]["termo"] == "Called by the Grave"
    assert linhas[2]["qtd_pedida"] == 2 and linhas[2]["termo"] == "MP24-EN017" and linhas[2]["tipo"] == "CODIGO"
    assert linhas[3]["qtd_pedida"] == 3 and linhas[3]["termo"] == "Dark Magician"
    assert linhas[4]["qtd_pedida"] == 2 and linhas[4]["termo"] == "Blue-Eyes White Dragon"
    assert linhas[5]["qtd_pedida"] == 3 and linhas[5]["termo"] == "Infinite Impermanence"
    assert linhas[6]["qtd_pedida"] == 1 and linhas[6]["termo"] == "Effect Veiler"
    assert linhas[7]["tipo"] == "YDK_PASSCODE" and linhas[7]["termo"] == "14558127"


def test_casar_lista_estoque_prioridades_ordenacao_e_filtro_preco(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "8001;yugioh_mp24-en017;Ash Blossom & Joyous Spring;10;12,00;15,00;EN;NM - Quase nova;Prismatic Secret Rare;Vender;;",
        "8002;yugioh_sdwd-pt001;Dragão Branco de Olhos Azuis;15;5,00;7,00;PT;NM - Quase nova;Comum;Vender;;",
        "8003;yugioh_mams-en010;Infinite Impermanence;12;8,00;10,00;EN;NM - Quase nova;Super Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MIX_2026-12-08.csv", cat_csv).json()["colecao_id"]
    itens = {it["codigo"]: it for it in client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]}

    # Ash Blossom: 2 cópias na variante base (15,00) + 1 cópia em variante extra mais barata (12,00)
    ash_id = itens["yugioh_mp24-en017"]["id"]
    client.patch(f"/api/estoque/{ash_id}", json={"quantidade": 2, "preco_venda_centavos": 1500, "observacao": "Pasta 1"})
    ash_cat_id = itens["yugioh_mp24-en017"]["catalogo_id"]
    client.post(
        "/api/estoque",
        json={
            "catalogo_id": ash_cat_id,
            "idioma": "PT",
            "qualidade": "NM - Quase nova",
            "raridade": "Ultra Rara",
            "status": "Vender",
            "quantidade": 1,
            "preco_venda_centavos": 1200,
            "observacao": "Pasta 2",
        },
    )

    # Dragão Branco: 1 cópia sem preço
    be_id = itens["yugioh_sdwd-pt001"]["id"]
    client.patch(f"/api/estoque/{be_id}", json={"quantidade": 1})

    # Infinite Impermanence: 1 cópia com preço (8,00) -> pedido de 3 dará PARCIAL
    imperm_id = itens["yugioh_mams-en010"]["id"]
    client.patch(f"/api/estoque/{imperm_id}", json={"quantidade": 1, "preco_venda_centavos": 800})

    lista = "\n".join([
        "3x MP24-EN017",           # match por código -> 1+2=3 -> ENCONTRADA (1200 + 2*1500 = 4200)
        "1x dragao branco",        # match parcial sem acento -> ENCONTRADA (sem preço)
        "3x Infinite Impermanence",# match exato nome -> PARCIAL (1/3 -> 800)
        "2x Forbidden Droplet",    # NAO_ENCONTRADA
        "14558127",                # YDK_PASSCODE
    ])

    resp = client.post("/api/estoque/casar-lista", json={"texto": lista, "apenas_com_preco": False})
    assert resp.status_code == 200
    data = resp.json()

    resumo = data["resumo"]
    assert resumo["total_linhas"] == 5
    assert resumo["encontradas"] == 2
    assert resumo["parciais"] == 1
    assert resumo["nao_encontradas"] == 1
    assert resumo["ydk_passcodes"] == 1
    assert resumo["total_unidades_atendiveis"] == 5  # 3 + 1 + 1
    assert resumo["subtotal_estimado_centavos"] == 5000  # 1200 + 3000 + 800

    # Verifica ordenação dos candidatos de Ash: menor preço (1200) primeiro
    ash_res = data["itens"][0]
    assert ash_res["status"] == "ENCONTRADA"
    assert len(ash_res["candidatos"]) == 2
    assert ash_res["candidatos"][0]["preco_venda_centavos"] == 1200
    assert ash_res["candidatos"][1]["preco_venda_centavos"] == 1500

    assert data["itens"][1]["status"] == "ENCONTRADA"
    assert data["itens"][2]["status"] == "PARCIAL"
    assert data["itens"][3]["status"] == "NAO_ENCONTRADA"
    assert data["itens"][4]["status"] == "YDK_PASSCODE"

    # Agora com apenas_com_preco=True: Dragão Branco (sem preço) não aparece
    resp_preco = client.post("/api/estoque/casar-lista", json={"texto": lista, "apenas_com_preco": True})
    assert resp_preco.status_code == 200
    data_preco = resp_preco.json()
    assert data_preco["itens"][1]["status"] == "NAO_ENCONTRADA"
    assert data_preco["resumo"]["encontradas"] == 1
    assert data_preco["resumo"]["nao_encontradas"] == 2
