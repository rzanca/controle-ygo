import json

import database


def _seed_colecao_multi(client):
    csv_cat = (
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco\n"
        "1001;RA04-PT001;Ash Blossom;15;2,00;10,00;PT;NM;Super Rare;Vender;1;\n"
        "1002;RA04-PT002;Common Card;30;1,00;1,50;PT;NM;Common;Vender;2;\n"
    ).encode("utf-8-sig")
    resp = client.post(
        "/api/importar/csv",
        files={"file": ("mypcards_ra04_2026-12-18.csv", csv_cat, "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    col_id = resp.json()["colecao_id"]

    with database.get_conn() as conn:
        cat1 = conn.execute("SELECT id FROM catalogo_cartas WHERE colecao_id = ? AND idproduto = '1001'", (col_id,)).fetchone()["id"]
        cat2 = conn.execute("SELECT id FROM catalogo_cartas WHERE colecao_id = ? AND idproduto = '1002'", (col_id,)).fetchone()["id"]
        conn.execute(
            "UPDATE catalogo_cartas SET raridades_possiveis_json = ? WHERE id = ?",
            (json.dumps(["Super Rare", "Quarter Century Secret Rare"]), cat1),
        )
        item_sr = conn.execute("SELECT id FROM estoque_itens WHERE catalogo_id = ?", (cat1,)).fetchone()["id"]
        conn.execute("UPDATE estoque_itens SET quantidade = 1, raridade = 'Super Rare', preco_venda_centavos = NULL, precificado_auto = 0 WHERE id = ?", (item_sr,))
        cur = conn.execute(
            """
            INSERT INTO estoque_itens (catalogo_id, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, precificado_auto, sincronizado_myp)
            VALUES (?, 'PT', 'NM', 'Quarter Century Secret Rare', 'Vender', 1, 5000, 0, 1)
            """,
            (cat1,),
        )
        item_qcsr = cur.lastrowid
        item_comum = conn.execute("SELECT id FROM estoque_itens WHERE catalogo_id = ?", (cat2,)).fetchone()["id"]
        conn.execute("UPDATE estoque_itens SET quantidade = 2, raridade = 'Common', preco_venda_centavos = NULL, precificado_auto = 0 WHERE id = ?", (item_comum,))
    return col_id, cat1, cat2, item_sr, item_qcsr, item_comum


def test_config_precificacao_e_fila_cotacao(client):
    col_id, _cat1, _cat2, _sr, _qcsr, _comum = _seed_colecao_multi(client)

    r_get = client.get("/api/precificacao/config")
    assert r_get.status_code == 200
    cfg = r_get.json()
    assert cfg["taxa_myp_pct"] == 11.0

    cfg["meu_apelido_myp"] = "MinhaLojaYGO"
    cfg["max_queda_pct"] = 20.0
    r_put = client.put("/api/precificacao/config", json=cfg)
    assert r_put.status_code == 200
    assert r_put.json()["meu_apelido_myp"] == "MinhaLojaYGO"

    # Fila inteligente deve incluir Ash Blossom (multi-raridade) e excluir Common Card (R$ 1,00)
    r_fila = client.get(f"/api/colecoes/{col_id}/fila-cotacao?modo=inteligente&min_preco_centavos=200")
    assert r_fila.status_code == 200
    data = r_fila.json()
    assert data["meu_apelido_myp"] == "MinhaLojaYGO"
    assert [it["idproduto"] for it in data["itens"]] == ["1001"]

    r_csv = client.get(f"/api/colecoes/{col_id}/fila-cotacao?modo=inteligente&formato=csv")
    assert r_csv.status_code == 200
    assert "idproduto;codigo;nome;jogo;url;multi_raridade;qtd_estoque" in r_csv.content.decode("utf-8-sig")


def test_importar_livro_csv_json_e_ignorar_proprio_vendedor(client):
    col_id, cat1, _cat2, _sr, _qcsr, _comum = _seed_colecao_multi(client)

    cfg = client.get("/api/precificacao/config").json()
    cfg["meu_apelido_myp"] = "MinhaLoja"
    client.put("/api/precificacao/config", json=cfg)

    csv_livro = (
        "idproduto;codigo;nome;raridade;qualidade;idioma;quantidade;preco;vendedor\n"
        "1001;RA04-PT001;Ash Blossom;Super Rare;NM;PT;2;10,00;LojaA\n"
        "1001;RA04-PT001;Ash Blossom;Super Rare;NM;PT;1;9,00;MinhaLoja\n"
        "1001;RA04-PT001;Ash Blossom;Super Rare;NM;PT;1;12,00;LojaB\n"
        "1001;RA04-PT001;Ash Blossom;Super Rare;NM;PT;1;14,00;LojaC\n"
        "1001;RA04-PT001;Ash Blossom;QCSR;NM;PT;1;100,00;LojaX\n"
        "1001;RA04-PT001;Ash Blossom;QCSR;NM;PT;1;110,00;LojaY\n"
    ).encode("utf-8-sig")

    resp = client.post(
        "/api/importar/csv",
        data={"colecao_id_manual": str(col_id)},
        files={"file": ("mypcards_ra04_livro_2026-12-18.csv", csv_livro, "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    rj = resp.json()
    assert rj["tipo"] == "LIVRO_OFERTAS"
    assert rj["ofertas_ignoradas_proprias"] == 1
    assert rj["ofertas_validas"] == 5

    with database.get_conn() as conn:
        b_sr = conn.execute(
            """
            SELECT p1_centavos, p2_centavos, p3_centavos, mediana_top3_centavos, qtd_ofertas
            FROM catalogo_livro_ofertas
            WHERE catalogo_id = ? AND raridade_norm = 'super rare' AND qualidade_grupo = 'NM' AND idioma_grupo = 'PT_EN'
            """,
            (cat1,),
        ).fetchone()
        assert b_sr["p1_centavos"] == 1000
        assert b_sr["p2_centavos"] == 1200
        assert b_sr["p3_centavos"] == 1400
        assert b_sr["mediana_top3_centavos"] == 1200
        assert b_sr["qtd_ofertas"] == 3

    # Reimporta via JSON clipboard com alta > 30% para gerar ref_anterior_centavos (spike)
    payload_json = {
        "schema": "controle_ygo_livro_myp_v1",
        "colecao_id": col_id,
        "idproduto": "1001",
        "codigo": "RA04-PT001",
        "nome": "Ash Blossom",
        "ofertas": [
            {"raridade": "Quarter Century Secret Rare", "qualidade": "NM", "idioma": "PT", "quantidade": 1, "preco_centavos": 16000, "vendedor": "LojaX"},
            {"raridade": "Quarter Century Secret Rare", "qualidade": "NM", "idioma": "PT", "quantidade": 1, "preco_centavos": 17000, "vendedor": "LojaY"},
        ],
    }
    r_json = client.post("/api/importar/livro-ofertas-json", json=payload_json)
    assert r_json.status_code == 200, r_json.text

    with database.get_conn() as conn:
        b_qcsr = conn.execute(
            """
            SELECT p2_centavos, ref_anterior_centavos
            FROM catalogo_livro_ofertas
            WHERE catalogo_id = ? AND raridade_norm = 'quarter century secret rare' AND qualidade_grupo = 'NM' AND idioma_grupo = 'PT_EN'
            """,
            (cat1,),
        ).fetchone()
        assert b_qcsr["p2_centavos"] == 17000
        assert b_qcsr["ref_anterior_centavos"] == 11000


def test_precificacao_lote_travas_preview_apply_e_undo(client):
    col_id, _cat1, _cat2, item_sr, item_qcsr, item_comum = _seed_colecao_multi(client)

    # Sem livro: multi-raridade bloqueada, Common Card aplicada
    r_prev = client.post(
        f"/api/colecoes/{col_id}/precificar-lote/preview",
        json={
            "base": "auto_livro",
            "percentual": 0,
            "piso_centavos": 50,
            "arredondamento_centavos": 10,
            "escopo": "todos",
            "ignorar_multi_raridade": True,
            "preservar_manuais": True,
        },
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()
    by_id = {it["id"]: it for it in prev["itens"]}
    assert by_id[item_sr]["status"] == "BLOQUEADO_MULTI_RARIDADE"
    assert by_id[item_comum]["status"] == "APLICAR"
    assert by_id[item_comum]["novo_preco_centavos"] == 100
    assert item_qcsr not in by_id  # preservado por ser manual (precificado_auto = 0)

    # Aplica e desfaz via Undo
    r_app = client.post(
        f"/api/colecoes/{col_id}/precificar-lote",
        json={
            "base": "auto_livro",
            "percentual": 0,
            "piso_centavos": 50,
            "arredondamento_centavos": 10,
            "escopo": "todos",
            "ignorar_multi_raridade": True,
            "preservar_manuais": True,
        },
    )
    assert r_app.status_code == 200
    res = r_app.json()
    assert res["atualizados"] == 1
    assert res["pulados_multi_raridade"] == 1
    assert res["pulados_manuais"] == 1
    assert res["undo_token"]

    r_undo = client.post("/api/estoque/lote/desfazer", json={"token": res["undo_token"]})
    assert r_undo.status_code == 200

    with database.get_conn() as conn:
        p_comum = conn.execute("SELECT preco_venda_centavos FROM estoque_itens WHERE id = ?", (item_comum,)).fetchone()["preco_venda_centavos"]
        assert p_comum is None


def test_precificacao_com_livro_e_radar_sem_falso_positivo(client):
    col_id, _cat1, _cat2, item_sr, item_qcsr, _item_comum = _seed_colecao_multi(client)

    # Antes de importar livro: QCSR (R$ 50,00 vs mín cat R$ 2,00) NÃO deve virar falso alerta ACIMA no Radar
    rad_antes = client.get(f"/api/estoque/radar-precos?colecao_id={col_id}").json()
    ids_antes = {it["id"] for it in rad_antes["itens"]}
    assert item_qcsr not in ids_antes

    # Importa livro só da QCSR e da Super Rare
    client.post(
        "/api/importar/livro-ofertas-json",
        json={
            "colecao_id": col_id,
            "idproduto": "1001",
            "codigo": "RA04-PT001",
            "nome": "Ash Blossom",
            "ofertas": [
                {"raridade": "Super Rare", "qualidade": "NM", "idioma": "PT", "quantidade": 1, "preco_centavos": 800, "vendedor": "A"},
                {"raridade": "Super Rare", "qualidade": "NM", "idioma": "PT", "quantidade": 1, "preco_centavos": 1000, "vendedor": "B"},
                {"raridade": "QCSR", "qualidade": "NM", "idioma": "PT", "quantidade": 1, "preco_centavos": 10000, "vendedor": "C"},
                {"raridade": "QCSR", "qualidade": "NM", "idioma": "PT", "quantidade": 1, "preco_centavos": 12000, "vendedor": "D"},
            ],
        },
    )

    # Agora no Radar, QCSR (R$ 50,00 vs Livro P2 R$ 120,00) aparece como ABAIXO (risco real!)
    rad_depois = client.get(f"/api/estoque/radar-precos?colecao_id={col_id}").json()
    by_id_rad = {it["id"]: it for it in rad_depois["itens"]}
    assert item_qcsr in by_id_rad
    assert by_id_rad[item_qcsr]["alerta"] == "ABAIXO"
    assert by_id_rad[item_qcsr]["fonte_ref"] == "LIVRO"
    assert by_id_rad[item_qcsr]["ref_centavos"] == 12000
    assert by_id_rad[item_qcsr]["baixa_liquidez"] is True

    # Reprecificação seletiva no Radar usando livro_p2
    r_rep = client.post(
        "/api/estoque/reprecificar-selecionados",
        json={
            "itens_ids": [item_sr, item_qcsr],
            "base": "livro_p2",
            "percentual": 0,
            "piso_centavos": 50,
            "arredondamento_centavos": 10,
        },
    )
    assert r_rep.status_code == 200
    assert r_rep.json()["atualizados"] == 2
    with database.get_conn() as conn:
        p_sr = conn.execute("SELECT preco_venda_centavos FROM estoque_itens WHERE id = ?", (item_sr,)).fetchone()["preco_venda_centavos"]
        p_qcsr = conn.execute("SELECT preco_venda_centavos FROM estoque_itens WHERE id = ?", (item_qcsr,)).fetchone()["preco_venda_centavos"]
        assert p_sr == 1000
        assert p_qcsr == 12000


def test_calibracao_html_real_myp_livro_e_aliases_pt_en():
    from pathlib import Path
    from services.livro_ofertas import normalizar_raridade_chave

    assert normalizar_raridade_chave("Ultra Rara, 1st") == "ultra rare"
    assert normalizar_raridade_chave("Ultra Rara") == normalizar_raridade_chave("Ultra Rare")
    assert normalizar_raridade_chave("Super Rara, Unlimited") == "super rare"
    assert normalizar_raridade_chave("Rara Secreta Quarto de Século") == "quarter century secret rare"
    assert normalizar_raridade_chave("Rara de Colecionador") == "collector's rare"
    assert normalizar_raridade_chave("Rara Definitiva") == "ultimate rare"

    root = Path(__file__).resolve().parent.parent
    userscript = (root / "userscripts" / "myp_assistido.user.js").read_text(encoding="utf-8")
    assert "@version      2.1.0" in userscript or "@version      2.0.2" in userscript
    for seletor in (
        "estoque-lista-nomevendedor",
        "estoque-lista-nomeenfoil",
        "estoque-lista-qualidadenome",
        "estoque-lista-quantidadeestoque",
        "estoque-lista-precoestoque",
        "moeda-promocao",
        "estoque_usuario_logado",
        "nome-vendedor-apelido",
        "extrairPaginacaoLivroDoc",
        "coletarOfertasComPaginacaoInteligente",
        "estoque-cert-page",
        "estoque-outros-page",
        "btn-copiar-livro-todas-myp",
    ):
        assert seletor in userscript


def test_fila_cotacao_inclui_raridades_alvo(client):
    col_id, _cat1, _cat2, _sr, _qcsr, _comum = _seed_colecao_multi(client)
    r_fila = client.get(f"/api/colecoes/{col_id}/fila-cotacao?modo=inteligente&min_preco_centavos=200")
    assert r_fila.status_code == 200
    itens = r_fila.json()["itens"]
    assert len(itens) == 1
    assert itens[0]["raridades_alvo"] == ["quarter century secret rare", "super rare"]
