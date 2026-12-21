from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
import json
import re
import urllib.error
import urllib.request

from services import agora_iso

CHAVE_CONFIG_MELHOR_ENVIO = "melhor_envio_config_v1"

URLS_MELHOR_ENVIO = {
    "sandbox": "https://sandbox.melhorenvio.com.br",
    "producao": "https://melhorenvio.com.br",
}

CONFIG_PADRAO_MELHOR_ENVIO: dict = {
    "ambiente": "sandbox",
    "token": "",
    "remetente": {
        "nome": "",
        "cpf": "",
        "email": "",
        "telefone": "",
        "cep": "",
        "logradouro": "",
        "numero": "",
        "complemento": "",
        "bairro": "",
        "cidade": "",
        "uf": "",
    },
    "pacote_padrao": {
        "altura_cm": 2,
        "largura_cm": 12,
        "comprimento_cm": 17,
        "peso_kg": 0.10,
        "seguro_padrao": False,
    },
}


def _limpar_digitos(val: str | None) -> str:
    return re.sub(r"\D+", "", str(val or ""))


def _centavos_para_decimal_str(centavos: int) -> str:
    dec = (Decimal(int(centavos or 0)) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return str(dec)


def _centavos_para_float(centavos: int) -> float:
    return float((Decimal(int(centavos or 0)) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _http_json(url: str, method: str = "GET", headers: dict | None = None, payload: dict | None = None, timeout: int = 15):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        raise RuntimeError(f"Melhor Envio HTTP {exc.code}: {body[:240]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Falha de conexão com Melhor Envio: {exc.reason}") from exc


def carregar_config_melhor_envio(conn) -> dict:
    cfg = deepcopy(CONFIG_PADRAO_MELHOR_ENVIO)
    row = conn.execute(
        "SELECT valor_json FROM app_config WHERE chave = ?",
        (CHAVE_CONFIG_MELHOR_ENVIO,),
    ).fetchone()
    if row:
        try:
            salvo = json.loads(row["valor_json"] or "{}")
            if isinstance(salvo, dict):
                amb = str(salvo.get("ambiente") or "sandbox").strip().lower()
                cfg["ambiente"] = amb if amb in ("sandbox", "producao") else "sandbox"
                cfg["token"] = str(salvo.get("token") or "").strip()
                if isinstance(salvo.get("remetente"), dict):
                    for k in cfg["remetente"]:
                        if k in salvo["remetente"]:
                            cfg["remetente"][k] = str(salvo["remetente"][k] or "").strip()
                if isinstance(salvo.get("pacote_padrao"), dict):
                    for k in cfg["pacote_padrao"]:
                        if k in salvo["pacote_padrao"] and salvo["pacote_padrao"][k] is not None:
                            cfg["pacote_padrao"][k] = salvo["pacote_padrao"][k]
        except (ValueError, TypeError):
            pass
    return cfg


def mascarar_config_melhor_envio(cfg: dict) -> dict:
    out = deepcopy(cfg)
    tok = out.pop("token", "") or ""
    out["token_configurado"] = bool(tok)
    if len(tok) > 10:
        out["token_preview"] = f"{tok[:6]}...{tok[-4:]}"
    elif tok:
        out["token_preview"] = "***"
    else:
        out["token_preview"] = ""
    return out


def salvar_config_melhor_envio(conn, dados: dict) -> dict:
    atual = carregar_config_melhor_envio(conn)
    amb = str(dados.get("ambiente") or atual["ambiente"]).strip().lower()
    if amb not in ("sandbox", "producao"):
        raise ValueError("Ambiente deve ser 'sandbox' ou 'producao'.")
    atual["ambiente"] = amb

    novo_token = str(dados.get("token") or "").strip()
    if novo_token:
        atual["token"] = novo_token

    if isinstance(dados.get("remetente"), dict):
        for k in atual["remetente"]:
            if k in dados["remetente"]:
                val = str(dados["remetente"][k] or "").strip()
                atual["remetente"][k] = val.upper() if k == "uf" else val

    if isinstance(dados.get("pacote_padrao"), dict):
        pac = dados["pacote_padrao"]
        for k in ("altura_cm", "largura_cm", "comprimento_cm"):
            if pac.get(k) is not None:
                atual["pacote_padrao"][k] = max(1, int(pac[k]))
        if pac.get("peso_kg") is not None:
            atual["pacote_padrao"]["peso_kg"] = max(0.01, float(pac["peso_kg"]))
        if pac.get("seguro_padrao") is not None:
            atual["pacote_padrao"]["seguro_padrao"] = bool(pac["seguro_padrao"])

    conn.execute(
        "INSERT OR REPLACE INTO app_config (chave, valor_json, atualizado_em) VALUES (?, ?, ?)",
        (CHAVE_CONFIG_MELHOR_ENVIO, json.dumps(atual, ensure_ascii=False), agora_iso()),
    )
    conn.commit()
    return mascarar_config_melhor_envio(atual)


def _headers_me(cfg: dict) -> dict:
    token = (cfg.get("token") or "").strip()
    if not token:
        raise ValueError("Token do Melhor Envio não configurado.")
    email = (cfg.get("remetente", {}).get("email") or "contato@controleygo.local").strip()
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": f"ControleYGO-MYP ({email})",
    }


def _base_url_me(cfg: dict) -> str:
    return URLS_MELHOR_ENVIO.get(cfg.get("ambiente") or "sandbox", URLS_MELHOR_ENVIO["sandbox"])


def montar_payload_cotacao(
    config: dict,
    destino_cep: str,
    pacote: dict | None = None,
    valor_seguro_centavos: int = 0,
) -> dict:
    rem_cep = _limpar_digitos(config.get("remetente", {}).get("cep"))
    dest_cep = _limpar_digitos(destino_cep)
    if len(rem_cep) != 8:
        raise ValueError("CEP do remetente inválido (informe 8 dígitos na configuração).")
    if len(dest_cep) != 8:
        raise ValueError("CEP de destino inválido (informe 8 dígitos).")

    pac = dict(config.get("pacote_padrao") or {})
    if pacote:
        pac.update({k: v for k, v in pacote.items() if v is not None})

    return {
        "from": {"postal_code": rem_cep},
        "to": {"postal_code": dest_cep},
        "package": {
            "height": max(1, int(pac.get("altura_cm") or 2)),
            "width": max(1, int(pac.get("largura_cm") or 12)),
            "length": max(1, int(pac.get("comprimento_cm") or 17)),
            "weight": max(0.01, float(pac.get("peso_kg") or 0.10)),
        },
        "options": {
            "insurance_value": _centavos_para_float(valor_seguro_centavos),
            "receipt": False,
            "own_hand": False,
        },
    }


def cotar_melhor_envio(
    conn,
    destino_cep: str = "",
    venda_id: int | None = None,
    pacote_override: dict | None = None,
    http_fn=None,
    valor_seguro_centavos: int | None = None,
) -> list[dict]:
    cfg = carregar_config_melhor_envio(conn)
    cep = _limpar_digitos(destino_cep)
    seguro_centavos = 0

    if venda_id is not None:
        v = conn.execute(
            """
            SELECT v.subtotal_cartas_centavos, v.desconto_centavos, c.cep AS cliente_cep
            FROM vendas v
            LEFT JOIN clientes c ON c.id = v.cliente_id
            WHERE v.id = ?
            """,
            (venda_id,),
        ).fetchone()
        if not v:
            raise LookupError("Venda não encontrada.")
        if not cep:
            cep = _limpar_digitos(v["cliente_cep"])
        if cfg["pacote_padrao"].get("seguro_padrao"):
            seguro_centavos = max(0, int(v["subtotal_cartas_centavos"] or 0) - int(v["desconto_centavos"] or 0))
    elif cfg["pacote_padrao"].get("seguro_padrao") and valor_seguro_centavos is not None:
        seguro_centavos = max(0, int(valor_seguro_centavos))

    payload = montar_payload_cotacao(cfg, cep, pacote_override, valor_seguro_centavos=seguro_centavos)
    url = f"{_base_url_me(cfg)}/api/v2/me/shipment/calculate"
    caller = http_fn or _http_json
    resp = caller(url, method="POST", headers=_headers_me(cfg), payload=payload)

    servicos = resp if isinstance(resp, list) else []
    out = []
    for s in servicos:
        preco_raw = s.get("custom_price") or s.get("price") or 0
        try:
            preco_centavos = int((Decimal(str(preco_raw)) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        except Exception:
            preco_centavos = 0
        empresa = ""
        if isinstance(s.get("company"), dict):
            empresa = s["company"].get("name") or ""
        out.append({
            "id": s.get("id"),
            "nome": s.get("name") or "",
            "empresa": empresa,
            "preco_centavos": preco_centavos,
            "prazo_dias": s.get("custom_delivery_time") or s.get("delivery_time"),
            "erro": s.get("error") or "",
        })
    return out


def montar_payload_carrinho(
    config: dict,
    venda: dict,
    cliente: dict,
    itens_venda: list[dict],
    servico_id: int,
    pacote: dict | None = None,
) -> dict:
    rem = config.get("remetente") or {}
    rem_cep = _limpar_digitos(rem.get("cep"))
    dest_cep = _limpar_digitos(cliente.get("cep"))
    if len(rem_cep) != 8 or len(dest_cep) != 8:
        raise ValueError("Remetente e destinatário precisam de CEP válido (8 dígitos).")

    pac = dict(config.get("pacote_padrao") or {})
    if pacote:
        pac.update({k: v for k, v in pacote.items() if v is not None})

    products = []
    total_produtos_centavos = 0
    for it in itens_venda:
        qtd = max(1, int(it.get("quantidade") or 1))
        unit_cent = max(1, int(it.get("preco_unitario_centavos") or 100))
        total_produtos_centavos += qtd * unit_cent
        products.append({
            "name": f"{it.get('nome_snapshot') or 'Carta TCG'} ({it.get('codigo_snapshot') or ''})".strip()[:120],
            "quantity": qtd,
            "unitary_value": _centavos_para_decimal_str(unit_cent),
        })

    seguro_centavos = total_produtos_centavos if pac.get("seguro_padrao") else 0

    from_data = {
        "name": (rem.get("nome") or "Remetente").strip(),
        "address": (rem.get("logradouro") or "").strip(),
        "number": (rem.get("numero") or "S/N").strip(),
        "complement": (rem.get("complemento") or "").strip(),
        "district": (rem.get("bairro") or "").strip(),
        "city": (rem.get("cidade") or "").strip(),
        "state_abbr": (rem.get("uf") or "").strip().upper(),
        "postal_code": rem_cep,
    }
    rem_tel = _limpar_digitos(rem.get("telefone"))
    if rem_tel:
        from_data["phone"] = rem_tel
    rem_email = (rem.get("email") or "").strip()
    if rem_email:
        from_data["email"] = rem_email
    rem_doc = _limpar_digitos(rem.get("cpf"))
    if len(rem_doc) == 14:
        from_data["company_document"] = rem_doc
    elif rem_doc:
        from_data["document"] = rem_doc

    to_data = {
        "name": (cliente.get("nome") or venda.get("comprador") or "Destinatário").strip(),
        "address": (cliente.get("logradouro") or "").strip(),
        "number": (cliente.get("numero") or "S/N").strip(),
        "complement": (cliente.get("complemento") or "").strip(),
        "district": (cliente.get("bairro") or "").strip(),
        "city": (cliente.get("cidade") or "").strip(),
        "state_abbr": (cliente.get("uf") or "").strip().upper(),
        "postal_code": dest_cep,
    }
    dest_tel = _limpar_digitos(cliente.get("whatsapp"))
    if dest_tel:
        to_data["phone"] = dest_tel
    dest_email = (cliente.get("email") or "").strip()
    if dest_email:
        to_data["email"] = dest_email
    dest_doc = _limpar_digitos(cliente.get("cpf"))
    if len(dest_doc) == 14:
        to_data["company_document"] = dest_doc
    elif dest_doc:
        to_data["document"] = dest_doc

    return {
        "service": int(servico_id),
        "from": from_data,
        "to": to_data,
        "products": products,
        "volumes": [
            {
                "height": max(1, int(pac.get("altura_cm") or 2)),
                "width": max(1, int(pac.get("largura_cm") or 12)),
                "length": max(1, int(pac.get("comprimento_cm") or 17)),
                "weight": max(0.01, float(pac.get("peso_kg") or 0.10)),
            }
        ],
        "options": {
            "insurance_value": _centavos_para_float(seguro_centavos),
            "receipt": False,
            "own_hand": False,
            "non_commercial": True,
        },
    }


def enviar_venda_para_carrinho(
    conn,
    venda_id: int,
    servico_id: int,
    transportadora: str = "",
    pacote_override: dict | None = None,
    http_fn=None,
    preco_frete_centavos: int | None = None,
) -> dict:
    cfg = carregar_config_melhor_envio(conn)
    venda = conn.execute("SELECT * FROM vendas WHERE id = ?", (venda_id,)).fetchone()
    if not venda:
        raise LookupError("Venda não encontrada.")
    if not venda["cliente_id"]:
        raise ValueError("Vincule um cliente com endereço completo à venda antes de enviar ao Melhor Envio.")
    cliente = conn.execute("SELECT * FROM clientes WHERE id = ?", (venda["cliente_id"],)).fetchone()
    if not cliente:
        raise LookupError("Cliente da venda não encontrado.")
    itens = [
        dict(r)
        for r in conn.execute("SELECT * FROM venda_itens WHERE venda_id = ? ORDER BY id ASC", (venda_id,)).fetchall()
    ]
    if not itens:
        raise ValueError("A venda não possui itens para Declaração de Conteúdo.")

    payload = montar_payload_carrinho(cfg, dict(venda), dict(cliente), itens, servico_id, pacote_override)
    url = f"{_base_url_me(cfg)}/api/v2/me/cart"
    caller = http_fn or _http_json
    resp = caller(url, method="POST", headers=_headers_me(cfg), payload=payload)

    order_id = str(resp.get("id") or "")
    if not order_id:
        raise RuntimeError("Melhor Envio não retornou ID do pedido no carrinho.")

    transp_nome = transportadora.strip() or (
        resp.get("service", {}).get("name") if isinstance(resp.get("service"), dict) else ""
    ) or f"Melhor Envio #{servico_id}"

    frete_real = 0
    if preco_frete_centavos is not None and int(preco_frete_centavos) > 0:
        frete_real = int(preco_frete_centavos)
    elif resp.get("price") is not None:
        try:
            frete_real = int(
                (Decimal(str(resp.get("price"))) * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            )
        except Exception:
            frete_real = 0

    liquido_atual = int(venda["liquido_centavos"] or 0)
    frete_atual = int(venda["frete_custo_real_centavos"] or 0)
    if frete_real > 0:
        saldo_frete = (
            int(venda["frete_recebido_centavos"] or 0)
            - frete_real
            - int(venda["custo_embalagem_centavos"] or 0)
        )
        liquido_atual = (
            int(venda["subtotal_cartas_centavos"] or 0)
            - int(venda["desconto_centavos"] or 0)
            - int(venda["taxa_myp_centavos"] or 0)
            + saldo_frete
        )
        frete_atual = frete_real
        conn.execute(
            """
            UPDATE vendas
            SET melhor_envio_order_id = ?, melhor_envio_status = 'NO_CARRINHO',
                transportadora = ?, frete_custo_real_centavos = ?, liquido_centavos = ?
            WHERE id = ?
            """,
            (order_id, transp_nome, frete_real, liquido_atual, venda_id),
        )
    else:
        conn.execute(
            """
            UPDATE vendas
            SET melhor_envio_order_id = ?, melhor_envio_status = 'NO_CARRINHO', transportadora = ?
            WHERE id = ?
            """,
            (order_id, transp_nome, venda_id),
        )
    conn.commit()
    return {
        "venda_id": venda_id,
        "melhor_envio_order_id": order_id,
        "melhor_envio_status": "NO_CARRINHO",
        "transportadora": transp_nome,
        "frete_custo_real_centavos": frete_atual,
        "liquido_centavos": liquido_atual,
    }


def consultar_rastreio_melhor_envio(conn, venda_id: int, http_fn=None) -> dict:
    cfg = carregar_config_melhor_envio(conn)
    venda = conn.execute("SELECT * FROM vendas WHERE id = ?", (venda_id,)).fetchone()
    if not venda:
        raise LookupError("Venda não encontrada.")
    order_id = (venda["melhor_envio_order_id"] or "").strip()
    if not order_id:
        raise ValueError("Esta venda ainda não possui etiqueta/order_id no Melhor Envio.")

    url = f"{_base_url_me(cfg)}/api/v2/me/orders/{order_id}"
    caller = http_fn or _http_json
    resp = caller(url, method="GET", headers=_headers_me(cfg))

    rastreio = str(resp.get("tracking") or resp.get("self_tracking") or venda["codigo_rastreio"] or "").strip()
    status_me = str(resp.get("status") or venda["melhor_envio_status"] or "").strip().upper()
    conn.execute(
        "UPDATE vendas SET codigo_rastreio = ?, melhor_envio_status = ? WHERE id = ?",
        (rastreio, status_me, venda_id),
    )
    conn.commit()
    return {
        "venda_id": venda_id,
        "melhor_envio_order_id": order_id,
        "codigo_rastreio": rastreio,
        "melhor_envio_status": status_me,
    }
