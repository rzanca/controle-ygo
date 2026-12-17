import database
from services.classificador_pastas import extrair_sigla_set


def _upload_csv(client, filename: str, content: str, jogo_manual: str = ""):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": "", "colecao_slug_manual": "", "jogo_manual": jogo_manual},
    )


def test_normalizar_codigo_e_sigla_set_ygo_e_pkm():
    ygo = database.normalizar_codigo_carta("yugioh_mams-en001p1")
    assert ygo["exato"] == "MAMS-EN001P1"
    assert ygo["base"] == "MAMS-EN001"
    assert ygo["base_sem_regiao"] == "MAMS-001"
    assert ygo["sufixo"] == "P1"
    assert extrair_sigla_set("yugioh_wisu-en001") == "WISU"

    pkm = database.normalizar_codigo_carta("pokemon_pbl_001/084")
    assert pkm["exato"] == "PBL-001/084"
    assert pkm["base"] == "PBL-001/084"
    assert pkm["base_sem_regiao"] == "PBL-001/084"
    assert pkm["sufixo"] == ""
    assert extrair_sigla_set("pokemon_pbl_001/084") == "PBL"


def test_importacao_multi_jogo_e_filtros_globais_dashboard(client):
    ygo_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "101;yugioh_wisu-en001;Vanquish Soul Razen;8;30,00;35,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    pkm_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "201;pokemon_pbl_001/084;Tropius;5;2,00;3,00;PT;NM - Quase nova;Reverse Foil;Vender;;",
        "202;pokemon_obf_125/197;Charizard ex / Charizard ex;12;45,00;50,00;PT;NM - Quase nova;Normal;Vender;;",
    ])

    r_ygo = _upload_csv(client, "mypcards_WISU_2026-12-15.csv", ygo_csv)
    assert r_ygo.status_code == 200
    col_ygo_id = r_ygo.json()["colecao_id"]

    r_pkm = _upload_csv(client, "mypcards_PBL_2026-12-15.csv", pkm_csv)
    assert r_pkm.status_code == 200
    col_pkm_id = r_pkm.json()["colecao_id"]

    cols = client.get("/api/colecoes").json()
    by_id = {c["id"]: c for c in cols}
    assert by_id[col_ygo_id]["jogo"] == "YGO"
    assert by_id[col_pkm_id]["jogo"] == "PKM"

    cols_pkm = client.get("/api/colecoes?jogo=PKM").json()
    assert [c["id"] for c in cols_pkm] == [col_pkm_id]

    it_ygo = client.get(f"/api/colecoes/{col_ygo_id}/itens").json()["itens"][0]
    it_pkm_1 = client.get(f"/api/colecoes/{col_pkm_id}/itens").json()["itens"][0]
    it_pkm_2 = client.get(f"/api/colecoes/{col_pkm_id}/itens").json()["itens"][1]

    client.patch(f"/api/estoque/{it_ygo['id']}", json={"quantidade": 2, "preco_venda_centavos": 3000})
    client.patch(f"/api/estoque/{it_pkm_1['id']}", json={"quantidade": 3, "preco_venda_centavos": 250})
    client.patch(f"/api/estoque/{it_pkm_2['id']}", json={"quantidade": 1, "preco_venda_centavos": 4500})

    g_all = client.get("/api/estoque/global").json()
    assert g_all["total_unidades"] == 6
    g_pkm = client.get("/api/estoque/global?jogo=PKM").json()
    assert g_pkm["total_unidades"] == 4
    assert all(it["colecao_jogo"] == "PKM" for it in g_pkm["itens"])

    d_pkm = client.get("/api/dashboard?jogo=PKM").json()
    assert d_pkm["estoque"]["unidades"] == 4
    assert all(r["jogo"] == "PKM" for r in d_pkm["roi_colecoes"])

    ins_pkm = client.get("/api/dashboard/insights?jogo=PKM").json()
    assert ins_pkm["alertas"]["sem_pasta"] == 2


def test_classificador_regras_separadas_ygo_e_pkm(client):
    pkm_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "301;pokemon_pbl_001/084;Tropius;5;2,00;3,00;PT;NM - Quase nova;Reverse Foil;Vender;;",
        "302;pokemon_pbl_002/084;Budew;5;1,00;1,50;PT;NM - Quase nova;Normal;Vender;;",
    ])
    col_pkm_id = _upload_csv(client, "mypcards_PBL_2026-12-15.csv", pkm_csv).json()["colecao_id"]
    itens = client.get(f"/api/colecoes/{col_pkm_id}/itens").json()["itens"]
    client.patch(f"/api/estoque/{itens[0]['id']}", json={"quantidade": 1, "preco_venda_centavos": 500})
    client.patch(f"/api/estoque/{itens[1]['id']}", json={"quantidade": 1, "preco_venda_centavos": 100})

    regras_pkm = client.get("/api/estoque/classificador/regras?jogo=PKM").json()
    assert regras_pkm["jogo"] == "PKM"
    assert regras_pkm["regras"][0]["destino"] == "PKM-FOIL"

    regras_ygo = client.get("/api/estoque/classificador/regras?jogo=YGO").json()
    assert regras_ygo["regras"][0]["destino"] == "FOIL"

    sim = client.post(
        "/api/estoque/classificador/simular",
        json={"colecao_id": col_pkm_id, "apenas_sem_pasta": True, "apenas_em_estoque": True},
    ).json()
    destinos = {s["codigo"]: s["pasta_sugerida"] for s in sim["sugestoes"]}
    assert destinos["pokemon_pbl_001/084"] == "PKM-FOIL"
    assert destinos["pokemon_pbl_002/084"] == "PKM-BLK"


def test_casar_lista_formato_pokemon_ptcgl(client):
    pkm_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "401;pokemon_pbl_001/084;Tropius;5;2,00;3,00;PT;NM - Quase nova;Normal;Vender;;",
        "402;pokemon_obf_125/197;Charizard ex / Charizard ex;12;45,00;50,00;PT;NM - Quase nova;Normal;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_PBL_2026-12-15.csv", pkm_csv).json()["colecao_id"]
    itens = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"]
    client.patch(f"/api/estoque/{itens[0]['id']}", json={"quantidade": 3, "preco_venda_centavos": 250})
    client.patch(f"/api/estoque/{itens[1]['id']}", json={"quantidade": 2, "preco_venda_centavos": 4500})

    res = client.post(
        "/api/estoque/casar-lista",
        json={
            "texto": "2 Tropius PBL 001\n1 Charizard ex OBF 125\n4 Dragapult ex TWM 130",
            "apenas_com_preco": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["resumo"]["encontradas"] == 2
    assert body["resumo"]["nao_encontradas"] == 1
    assert body["itens"][0]["candidatos"][0]["codigo"] == "pokemon_pbl_001/084"
    assert body["itens"][1]["candidatos"][0]["codigo"] == "pokemon_obf_125/197"


def test_atalho_liga_yugioh_e_invariante_offline(client):
    liga_js = client.get("/static/js/liga_ygo.js")
    assert liga_js.status_code == 200
    assert "extrairNomeBuscaLiga" in liga_js.text
    assert "abrirConsultaLigaYugioh" in liga_js.text

    main_js = client.get("/static/js/main.js").text
    assert "abrirConsultaLigaYugioh" in main_js

    for rota in ("/", "/static/styles.css", "/static/js/estoque_grid.js"):
        resp = client.get(rota)
        assert resp.status_code == 200
        assert "http://" not in resp.text
        assert "https://" not in resp.text


def test_index_html_sem_ids_duplicados(client):
    import re
    from collections import Counter

    html = client.get("/").text
    ids = re.findall(r"""\bid\s*=\s*(?:"([^"]+)"|'([^']+)')""", html)
    lista_ids = [a or b for a, b in ids]
    duplicados = [k for k, v in Counter(lista_ids).items() if v > 1]
    assert duplicados == []

    assert html.count('id="vsub-decklist"') == 1
    assert html.count('id="vsub-reservas"') == 1

    m_vendas = re.search(r'<section id="tab-vendas"[\s\S]*?</section>', html)
    assert m_vendas is not None
    bloco_vendas = m_vendas.group(0)
    assert 'id="vsub-decklist"' in bloco_vendas
    assert 'id="vsub-reservas"' in bloco_vendas
