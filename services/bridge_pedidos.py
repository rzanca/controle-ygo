import json

import database
from schemas import (
    BridgePedidosStatusIn,
    BridgeYugipediaIn,
    PedidoMypImportIn,
)
from services import bridge as bridge_svc
from services.pedido_myp import resolver_pedido_myp
from services.yugipedia_match import analisar_yugipedia_preview


def _extrair_chaves_yugipedia(registros: list[dict]) -> tuple[set[str], set[str]]:
    bases: set[str] = set()
    prefixos: set[str] = set()
    for reg in registros:
        cod = str(reg.get("yugipedia_card_number") or reg.get("card number") or reg.get("codigo") or "").strip()
        if not cod:
            continue
        info = database.normalizar_codigo_carta(cod)
        base_sr = info.get("base_sem_regiao") or ""
        if base_sr:
            bases.add(base_sr)
            if "-" in base_sr:
                prefixos.add(base_sr.split("-", 1)[0])
    return bases, prefixos


def _auto_resolver_colecao_yugipedia(conn, yugipedia_url: str, registros: list[dict]):
    url_limpa = str(yugipedia_url or "").strip()
    if url_limpa:
        row = conn.execute(
            "SELECT * FROM colecoes WHERE yugipedia_url = ? LIMIT 1",
            (url_limpa,),
        ).fetchone()
        if row:
            return row

    bases_yugi, prefixos_yugi = _extrair_chaves_yugipedia(registros)
    if not bases_yugi and not prefixos_yugi:
        return None

    colecoes_ygo = conn.execute(
        "SELECT * FROM colecoes WHERE COALESCE(NULLIF(jogo, ''), 'YGO') = 'YGO'"
    ).fetchall()
    if not colecoes_ygo:
        return None

    melhores: list[tuple[float, int, object]] = []
    for col in colecoes_ygo:
        cats = conn.execute(
            "SELECT codigo FROM catalogo_cartas WHERE colecao_id = ?",
            (int(col["id"]),),
        ).fetchall()
        bases_cat: set[str] = set()
        prefixos_cat: set[str] = set()
        for c in cats:
            info = database.normalizar_codigo_carta(c["codigo"] or "")
            bsr = info.get("base_sem_regiao") or ""
            if bsr:
                bases_cat.add(bsr)
                if "-" in bsr:
                    prefixos_cat.add(bsr.split("-", 1)[0])
        if not bases_cat:
            continue
        inter_bases = len(bases_yugi & bases_cat)
        ratio = inter_bases / max(1, len(bases_yugi))
        if ratio < 0.3 and prefixos_yugi:
            inter_pref = len(prefixos_yugi & prefixos_cat)
            if inter_pref > 0 and len(prefixos_yugi) == 1:
                # Só aceita fallback de prefixo único se todas as cartas forem daquele set
                pref_alvo = next(iter(prefixos_yugi))
                if pref_alvo in prefixos_cat and len(prefixos_cat) == 1:
                    ratio = max(ratio, 0.3)
        if ratio >= 0.3:
            melhores.append((ratio, inter_bases, col))

    if not melhores:
        return None
    melhores.sort(key=lambda x: (x[0], x[1]), reverse=True)
    if len(melhores) >= 2 and melhores[0][0] == melhores[1][0] and melhores[0][1] == melhores[1][1]:
        return None
    return melhores[0][2]


def processar_yugipedia_bridge(conn, body: BridgeYugipediaIn) -> dict:
    col_row = None
    if body.colecao_id:
        col_row = conn.execute("SELECT * FROM colecoes WHERE id = ?", (int(body.colecao_id),)).fetchone()
        if not col_row:
            raise LookupError("Coleção informada não encontrada.")
    else:
        col_row = _auto_resolver_colecao_yugipedia(conn, body.yugipedia_url, body.registros)

    url_limpa = str(body.yugipedia_url or "").strip()
    if col_row:
        col_id = int(col_row["id"])
        col_slug = col_row["nome_slug"]
        nome_exib = col_row["nome_exibicao"]
        if url_limpa:
            conn.execute("UPDATE colecoes SET yugipedia_url = ? WHERE id = ?", (url_limpa, col_id))
        preview = analisar_yugipedia_preview(
            conn, col_id, col_slug, col_row["opcoes_json"] or "{}", body.registros
        )
        resumo = preview.get("resumo") or {}
        inbox_id = bridge_svc.criar_ou_atualizar_inbox(
            conn,
            tipo="YUGIPEDIA_PREVIEW",
            colecao_id=col_id,
            titulo=f"Yugipedia — {nome_exib}",
            resumo=resumo,
            payload=preview,
            substituir_pendente_mesma_colecao=True,
        )
        return {
            "resolvido": True,
            "colecao_id": col_id,
            "colecao_slug": col_slug,
            "inbox_id": inbox_id,
            "resumo": resumo,
        }

    titulo_set = (body.nome_set or "").strip() or "Set não vinculado"
    payload_pendente = {
        "pendente_vinculo": True,
        "nome_set": body.nome_set,
        "yugipedia_url": url_limpa,
        "registros": body.registros,
    }
    resumo = {"total_cartas": len(body.registros), "pendente_vinculo": True}
    inbox_id = bridge_svc.criar_ou_atualizar_inbox(
        conn,
        tipo="YUGIPEDIA_PREVIEW",
        colecao_id=None,
        referencia_externa=url_limpa,
        titulo=f"Yugipedia — {titulo_set}",
        resumo=resumo,
        payload=payload_pendente,
        substituir_pendente_mesma_ref=bool(url_limpa),
    )
    return {
        "resolvido": False,
        "inbox_id": inbox_id,
        "total_cartas": len(body.registros),
    }


def vincular_colecao_inbox_yugipedia(conn, inbox_id: int, colecao_id: int) -> dict:
    det = bridge_svc.obter_inbox_detalhe(conn, inbox_id)
    if not det or det.get("tipo") != "YUGIPEDIA_PREVIEW":
        raise LookupError("Item YUGIPEDIA_PREVIEW não encontrado na inbox.")
    col = conn.execute("SELECT * FROM colecoes WHERE id = ?", (int(colecao_id),)).fetchone()
    if not col:
        raise LookupError("Coleção destino não encontrada.")

    payload_atual = det.get("payload") or {}
    registros = payload_atual.get("registros") or []
    url_limpa = str(payload_atual.get("yugipedia_url") or "").strip()
    if url_limpa:
        conn.execute("UPDATE colecoes SET yugipedia_url = ? WHERE id = ?", (url_limpa, int(colecao_id)))

    preview = analisar_yugipedia_preview(
        conn, int(col["id"]), col["nome_slug"], col["opcoes_json"] or "{}", registros
    )
    resumo = preview.get("resumo") or {}
    conn.execute(
        """
        UPDATE bridge_inbox
        SET colecao_id = ?, titulo = ?, resumo_json = ?, payload_json = ?
        WHERE id = ?
        """,
        (
            int(col["id"]),
            f"Yugipedia — {col['nome_exibicao']}",
            json.dumps(resumo, ensure_ascii=False),
            json.dumps(preview, ensure_ascii=False),
            inbox_id,
        ),
    )
    return {
        "inbox_id": inbox_id,
        "colecao_id": int(col["id"]),
        "colecao_slug": col["nome_slug"],
        "preview": preview,
    }


def receber_pedido_myp_bridge(conn, body: PedidoMypImportIn) -> dict:
    res = resolver_pedido_myp(conn, body)
    pedido_id = str(res.get("pedido_id") or "").strip()
    comprador_nome = (
        res.get("comprador_sugerido", {}).get("nome")
        or res.get("comprador_sugerido", {}).get("apelido_myp")
        or "Comprador MYP"
    )

    if not res.get("duplicado"):
        inbox_id = bridge_svc.criar_ou_atualizar_inbox(
            conn,
            tipo="PEDIDO_MYP",
            referencia_externa=pedido_id,
            titulo=f"Pedido MYP #{pedido_id} — {comprador_nome}",
            resumo={
                "pedido_id": pedido_id,
                "comprador": comprador_nome,
                "total_itens": len(res.get("itens") or []),
                "status_pagamento": res.get("status_pagamento"),
                "subtotal_centavos": int(body.valores.subtotal_centavos or 0),
            },
            payload=res,
            substituir_pendente_mesma_ref=bool(pedido_id),
        )
        return {
            "acao": "INBOX_CRIADA",
            "pedido_id": pedido_id,
            "inbox_id": inbox_id,
            "total_itens": len(res.get("itens") or []),
            "comprador_nome": comprador_nome,
        }

    venda_id = int(res["venda_existente_id"])
    venda = conn.execute("SELECT * FROM vendas WHERE id = ?", (venda_id,)).fetchone()
    updates: dict[str, str] = {}
    if venda:
        if venda["status_pagamento"] == "PENDENTE" and res["status_pagamento"] == "PAGO":
            updates["status_pagamento"] = "PAGO"
        cod_rastreio = str(body.rastreio.codigo_rastreio or "").strip() if body.rastreio else ""
        transp = str(body.rastreio.transportadora or "").strip() if body.rastreio else ""
        if cod_rastreio and not str(venda["codigo_rastreio"] or "").strip():
            updates["codigo_rastreio"] = cod_rastreio
            if transp:
                updates["transportadora"] = transp
        if updates:
            bridge_svc.garantir_backup_se_ativo(conn, "sync_pedido")
            sets = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(f"UPDATE vendas SET {sets} WHERE id = ?", [*updates.values(), venda_id])

    return {
        "acao": "VENDA_ATUALIZADA",
        "venda_id": venda_id,
        "pedido_id": pedido_id,
        "campos_atualizados": list(updates.keys()),
    }


def conferir_pedidos_status_bridge(conn, body: BridgePedidosStatusIn) -> dict:
    out: list[dict] = []
    for p in body.pedidos:
        pid = str(p.pedido_id or "").strip()
        if not pid:
            continue
        venda = conn.execute(
            """
            SELECT id, status_pagamento, codigo_rastreio, transportadora
            FROM vendas
            WHERE observacao LIKE ?
            ORDER BY id DESC LIMIT 1
            """,
            (f"%Pedido MYP #{pid}%",),
        ).fetchone()
        inbox = conn.execute(
            """
            SELECT id FROM bridge_inbox
            WHERE tipo = 'PEDIDO_MYP' AND status = 'PENDENTE' AND referencia_externa = ?
            ORDER BY id DESC LIMIT 1
            """,
            (pid,),
        ).fetchone()

        status_myp_norm = database.normalizar_texto(p.status_myp)
        pgto_myp_norm = str(p.status_pagamento or "").strip().upper()
        ja_enviado_myp = any(
            termo in status_myp_norm
            for termo in ("enviad", "entreg", "concluid", "postad", "finalizad")
        )

        if not venda:
            situacao = "NA_INBOX" if inbox else "NOVO_NO_MYP"
            out.append(
                {
                    "pedido_id": pid,
                    "situacao": situacao,
                    "venda_id": None,
                    "inbox_id": int(inbox["id"]) if inbox else None,
                    "codigo_rastreio_local": "",
                    "transportadora_local": "",
                    "status_pagamento_local": "",
                }
            )
            continue

        rastreio_local = str(venda["codigo_rastreio"] or "").strip()
        transp_local = str(venda["transportadora"] or "").strip()
        pgto_local = str(venda["status_pagamento"] or "").strip().upper()

        if rastreio_local and not ja_enviado_myp:
            situacao = "AGUARDANDO_ENVIO_COM_RASTREIO"
        elif pgto_local == "PENDENTE" and pgto_myp_norm == "PAGO":
            situacao = "STATUS_PGTO_DIVERGENTE"
        else:
            situacao = "SINCRONIZADO"

        out.append(
            {
                "pedido_id": pid,
                "situacao": situacao,
                "venda_id": int(venda["id"]),
                "inbox_id": int(inbox["id"]) if inbox else None,
                "codigo_rastreio_local": rastreio_local,
                "transportadora_local": transp_local,
                "status_pagamento_local": pgto_local,
            }
        )

    return {"total": len(out), "itens": out}


def obter_rastreio_pedido_bridge(conn, pedido_id: str) -> dict:
    pid = str(pedido_id or "").strip()
    venda = conn.execute(
        """
        SELECT id, status_pagamento, codigo_rastreio, transportadora, melhor_envio_status
        FROM vendas
        WHERE observacao LIKE ?
        ORDER BY id DESC LIMIT 1
        """,
        (f"%Pedido MYP #{pid}%",),
    ).fetchone()
    if not venda:
        return {"encontrado": False, "pedido_id": pid}
    return {
        "encontrado": True,
        "venda_id": int(venda["id"]),
        "pedido_id": pid,
        "status_pagamento": venda["status_pagamento"] or "",
        "codigo_rastreio": venda["codigo_rastreio"] or "",
        "transportadora": venda["transportadora"] or "",
        "melhor_envio_status": venda["melhor_envio_status"] or "",
        "mensagem_padrao": "Muito obrigado pela compra! Segue o código de rastreio do seu pedido.",
    }
