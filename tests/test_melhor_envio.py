from services import melhor_envio as me_svc


def _upload_csv(client, filename: str, content: str):
    return client.post(
        "/api/importar/csv",
        files={"file": (filename, content.encode("utf-8-sig"), "text/csv")},
        data={"colecao_id_manual": "", "colecao_slug_manual": ""},
    )


def test_config_melhor_envio_mascaramento_token(client):
    r_put = client.put(
        "/api/envios/melhor-envio/config",
        json={
            "ambiente": "sandbox",
            "token": "Bearer_Secreto_1234567890_XYZ",
            "remetente": {
                "nome": "Loja YGO",
                "cpf": "123.456.789-00",
                "email": "loja@exemplo.com",
                "telefone": "55999999999",
                "cep": "98925-000",
                "logradouro": "Rua Central",
                "numero": "100",
                "bairro": "Centro",
                "cidade": "Horizontina",
                "uf": "rs",
            },
            "pacote_padrao": {"altura_cm": 2, "largura_cm": 12, "comprimento_cm": 17, "peso_kg": 0.1, "seguro_padrao": False},
        },
    )
    assert r_put.status_code == 200
    cfg = r_put.json()
    assert cfg["token_configurado"] is True
    assert "1234567890" not in cfg["token_preview"]
    assert cfg["remetente"]["uf"] == "RS"

    # Reenvio com token vazio não pode sobrescrever o token salvo
    r_put2 = client.put(
        "/api/envios/melhor-envio/config",
        json={"ambiente": "sandbox", "token": ""},
    )
    assert r_put2.status_code == 200
    assert r_put2.json()["token_configurado"] is True


def test_melhor_envio_cotacao_carrinho_declaracao_conteudo_e_rastreio(client, monkeypatch):
    client.put(
        "/api/envios/melhor-envio/config",
        json={
            "ambiente": "sandbox",
            "token": "TOKEN_SANDBOX_VALIDO",
            "remetente": {
                "nome": "Loja Remetente",
                "cpf": "111.222.333-44",
                "email": "rem@exemplo.com",
                "telefone": "55999990000",
                "cep": "98925000",
                "logradouro": "Av Brasil",
                "numero": "10",
                "bairro": "Centro",
                "cidade": "Horizontina",
                "uf": "RS",
            },
            "pacote_padrao": {"altura_cm": 2, "largura_cm": 12, "comprimento_cm": 17, "peso_kg": 0.1, "seguro_padrao": False},
        },
    )

    cli = client.post(
        "/api/clientes",
        json={
            "nome": "Comprador Completo",
            "whatsapp": "11988887777",
            "cidade": "São Paulo",
            "cpf": "999.888.777-66",
            "email": "comp@exemplo.com",
            "cep": "01001-000",
            "logradouro": "Praça da Sé",
            "numero": "50",
            "bairro": "Sé",
            "uf": "SP",
        },
    ).json()
    assert cli["cep"] == "01001-000"
    assert cli["uf"] == "SP"

    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "9001;yugioh_mams-en090;Blue-Eyes White Dragon;10;25,00;30,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-15.csv", cat_csv).json()["colecao_id"]
    item = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    client.patch(f"/api/estoque/{item['id']}", json={"quantidade": 3, "preco_venda_centavos": 2550})

    venda = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-16",
            "canal": "MYP",
            "cliente_id": cli["id"],
            "itens": [{"estoque_item_id": item["id"], "quantidade": 2, "preco_unitario_centavos": 2550}],
        },
    ).json()
    venda_id = venda["id"]

    chamadas = []

    def fake_http(url, method="GET", headers=None, payload=None, timeout=15):
        chamadas.append({"url": url, "method": method, "payload": payload})
        if url.endswith("/shipment/calculate"):
            return [
                {"id": 1, "name": "PAC", "price": "22.50", "delivery_time": 7, "company": {"name": "Correios"}},
                {"id": 2, "name": "SEDEX", "price": "38.90", "delivery_time": 3, "company": {"name": "Correios"}},
            ]
        if url.endswith("/cart"):
            return {"id": "me-order-999", "service": {"name": "PAC"}}
        if url.endswith("/orders/me-order-999"):
            return {"id": "me-order-999", "status": "posted", "tracking": "BR123456789XY"}
        return {}

    monkeypatch.setattr(me_svc, "_http_json", fake_http)

    r_cot = client.post("/api/envios/melhor-envio/cotar", json={"venda_id": venda_id})
    assert r_cot.status_code == 200
    servicos = r_cot.json()["servicos"]
    assert len(servicos) == 2
    assert servicos[0]["preco_centavos"] == 2250

    r_cart = client.post(
        "/api/envios/melhor-envio/carrinho",
        json={"venda_id": venda_id, "servico_id": 1, "transportadora": "Correios PAC"},
    )
    assert r_cart.status_code == 200
    assert r_cart.json()["melhor_envio_order_id"] == "me-order-999"
    assert r_cart.json()["melhor_envio_status"] == "NO_CARRINHO"

    cart_payload = chamadas[1]["payload"]
    assert cart_payload["options"]["non_commercial"] is True
    assert len(cart_payload["products"]) == 1
    assert cart_payload["products"][0]["quantity"] == 2
    assert cart_payload["products"][0]["unitary_value"] == "25.50"

    r_sync = client.post(f"/api/envios/vendas/{venda_id}/rastreio", json={"sincronizar_melhor_envio": True})
    assert r_sync.status_code == 200
    assert r_sync.json()["codigo_rastreio"] == "BR123456789XY"
    assert r_sync.json()["melhor_envio_status"] == "POSTED"

    # Rastreio manual também funciona
    r_man = client.post(
        f"/api/envios/vendas/{venda_id}/rastreio",
        json={"codigo_rastreio": "CR987654321BR", "transportadora": "Carta Registrada"},
    )
    assert r_man.status_code == 200
    assert r_man.json()["codigo_rastreio"] == "CR987654321BR"


def test_importar_pedido_myp_e_salvar_cliente_completo_e_rastreio(client):
    cat_csv = "\r\n".join([
        "idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco",
        "9101;yugioh_mams-en091;Dark Magician Girl;10;20,00;25,00;PT;NM - Quase nova;Ultra Rara;Vender;;",
    ])
    col_id = _upload_csv(client, "mypcards_MAMS_2026-12-16.csv", cat_csv).json()["colecao_id"]
    item = client.get(f"/api/colecoes/{col_id}/itens").json()["itens"][0]
    client.patch(f"/api/estoque/{item['id']}", json={"quantidade": 3, "preco_venda_centavos": 2200})

    payload_myp = {
        "schema": "controle_ygo_pedido_myp_v1",
        "pedido_id": "990011",
        "data": "2026-12-17",
        "status_pagamento": "PAGO",
        "comprador": {
            "nome": "Comprador Ficticio",
            "apelido_myp": "comp_ficticio",
            "cidade": "Niterói",
            "uf": "RJ",
            "cep": "24230-000",
            "cpf": "000.000.000-00",
            "logradouro": "Rua Exemplo",
            "numero": "100",
            "complemento": "Apt 201",
            "bairro": "Centro",
        },
        "rastreio": {
            "codigo_rastreio": "AA000000000BR",
            "transportadora": "Correios",
        },
        "valores": {
            "subtotal_centavos": 2200,
            "frete_recebido_centavos": 1200,
            "frete_modalidade": "PAC",
            "taxa_myp_centavos": 220,
            "taxa_pct": 10.0,
            "liquido_myp_centavos": 3180,
        },
        "itens": [
            {
                "idestoque_myp": "",
                "idproduto": "9101",
                "codigo": "yugioh_mams-en091",
                "nome": "Dark Magician Girl",
                "idioma": "PT",
                "raridade": "Ultra Rara",
                "qualidade": "NM - Quase nova",
                "quantidade": 1,
                "preco_unitario_centavos": 2200,
                "total_centavos": 2200,
            }
        ],
    }

    r_imp = client.post("/api/vendas/importar-pedido-myp", json=payload_myp)
    assert r_imp.status_code == 200
    imp = r_imp.json()
    assert imp["rastreio"]["codigo_rastreio"] == "AA000000000BR"
    assert imp["rastreio"]["transportadora"] == "Correios"
    assert imp["comprador_sugerido"]["cpf"] == "000.000.000-00"
    assert imp["comprador_sugerido"]["logradouro"] == "Rua Exemplo"
    assert imp["comprador_sugerido"]["uf"] == "RJ"

    r_venda = client.post(
        "/api/vendas",
        json={
            "data": "2026-12-17",
            "canal": "MYP",
            "comprador": "Comprador Ficticio",
            "salvar_cliente_novo": True,
            "comprador_dados": imp["comprador_sugerido"],
            "codigo_rastreio": imp["rastreio"]["codigo_rastreio"],
            "transportadora": imp["rastreio"]["transportadora"],
            "observacao": imp["observacao_sugerida"],
            "itens": [{"estoque_item_id": item["id"], "quantidade": 1, "preco_unitario_centavos": 2200}],
        },
    )
    assert r_venda.status_code == 200
    venda_id = r_venda.json()["id"]

    clientes = client.get("/api/clientes").json()
    cli = next(c for c in clientes if c["nome"] == "Comprador Ficticio")
    assert cli["cpf"] == "000.000.000-00"
    assert cli["logradouro"] == "Rua Exemplo"
    assert cli["numero"] == "100"
    assert cli["complemento"] == "Apt 201"
    assert cli["bairro"] == "Centro"
    assert cli["cidade"] == "Niterói"
    assert cli["uf"] == "RJ"
    assert cli["cep"] == "24230-000"

    vendas = client.get("/api/vendas").json()["vendas"]
    v = next(x for x in vendas if x["id"] == venda_id)
    assert v["codigo_rastreio"] == "AA000000000BR"
    assert v["transportadora"] == "Correios"
