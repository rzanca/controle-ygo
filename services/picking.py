import sqlite3


def _ordenar_e_formatar_itens(rows: list[sqlite3.Row]) -> list[dict]:
    preparados = []
    for r in rows:
        pasta_raw = (r["local_pasta"] or "").strip()
        colecao_nome = (r["colecao_nome"] or "").strip()
        codigo = r["codigo_snapshot"] or ""
        qtd = int(r["quantidade"] or 0)
        unit = int(r["preco_unitario_centavos"] or 0)

        preparados.append(
            {
                "_sort": (
                    0 if pasta_raw else 1,
                    pasta_raw.lower(),
                    colecao_nome.lower(),
                    codigo.upper(),
                    r["id"],
                ),
                "local_pasta": pasta_raw or "Sem pasta definida",
                "colecao_nome": colecao_nome,
                "codigo": codigo,
                "nome": r["nome_snapshot"] or "",
                "variante": r["variante_snapshot"] or "",
                "quantidade": qtd,
                "preco_unitario_centavos": unit,
                "subtotal_item_centavos": qtd * unit,
            }
        )

    preparados.sort(key=lambda x: x["_sort"])
    for it in preparados:
        it.pop("_sort", None)
    return preparados


def montar_picking_venda(conn: sqlite3.Connection, venda_id: int) -> dict | None:
    v = conn.execute(
        """
        SELECT v.*, c.nome AS cli_nome
        FROM vendas v
        LEFT JOIN clientes c ON c.id = v.cliente_id
        WHERE v.id = ?
        """,
        (venda_id,),
    ).fetchone()
    if not v:
        return None

    rows = conn.execute(
        """
        SELECT
            vi.id,
            vi.codigo_snapshot,
            vi.nome_snapshot,
            vi.variante_snapshot,
            vi.quantidade,
            vi.preco_unitario_centavos,
            e.observacao AS local_pasta,
            col.nome_exibicao AS colecao_nome
        FROM venda_itens vi
        LEFT JOIN estoque_itens e ON e.id = vi.estoque_item_id
        LEFT JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        LEFT JOIN colecoes col ON col.id = cat.colecao_id
        WHERE vi.venda_id = ?
        """,
        (venda_id,),
    ).fetchall()

    itens = _ordenar_e_formatar_itens(rows)
    qtd_cartas = sum(it["quantidade"] for it in itens)
    subtotal = int(v["subtotal_cartas_centavos"] or 0)
    desconto = int(v["desconto_centavos"] or 0)
    frete_rec = int(v["frete_recebido_centavos"] or 0)
    total_cliente = max(0, subtotal - desconto + frete_rec)

    return {
        "tipo": "VENDA",
        "id": v["id"],
        "data": v["data"],
        "valido_ate": None,
        "canal": v["canal"],
        "forma_pagamento": v["forma_pagamento"],
        "status_pagamento": v["status_pagamento"],
        "cliente_nome": v["cli_nome"] or v["comprador"] or "Não informado",
        "observacao": v["observacao"] or "",
        "totais": {
            "qtd_cartas": qtd_cartas,
            "subtotal_centavos": subtotal,
            "desconto_centavos": desconto,
            "frete_recebido_centavos": frete_rec,
            "total_cliente_centavos": total_cliente,
        },
        "itens": itens,
    }


def montar_picking_reserva(conn: sqlite3.Connection, reserva_id: int) -> dict | None:
    r = conn.execute(
        """
        SELECT r.*, c.nome AS cli_nome
        FROM reservas r
        LEFT JOIN clientes c ON c.id = r.cliente_id
        WHERE r.id = ?
        """,
        (reserva_id,),
    ).fetchone()
    if not r:
        return None

    rows = conn.execute(
        """
        SELECT
            ri.id,
            ri.codigo_snapshot,
            ri.nome_snapshot,
            ri.variante_snapshot,
            ri.quantidade,
            ri.preco_unitario_centavos,
            e.observacao AS local_pasta,
            col.nome_exibicao AS colecao_nome
        FROM reserva_itens ri
        LEFT JOIN estoque_itens e ON e.id = ri.estoque_item_id
        LEFT JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        LEFT JOIN colecoes col ON col.id = cat.colecao_id
        WHERE ri.reserva_id = ?
        """,
        (reserva_id,),
    ).fetchall()

    itens = _ordenar_e_formatar_itens(rows)
    qtd_cartas = sum(it["quantidade"] for it in itens)
    subtotal = sum(it["subtotal_item_centavos"] for it in itens)

    return {
        "tipo": "RESERVA",
        "id": r["id"],
        "data": (r["criado_em"] or "")[:10],
        "valido_ate": r["valido_ate"],
        "canal": "RESERVA",
        "forma_pagamento": "",
        "status_pagamento": r["status"],
        "cliente_nome": r["cli_nome"] or r["comprador"] or "Avulso",
        "observacao": r["observacao"] or "",
        "totais": {
            "qtd_cartas": qtd_cartas,
            "subtotal_centavos": subtotal,
            "desconto_centavos": 0,
            "frete_recebido_centavos": 0,
            "total_cliente_centavos": subtotal,
        },
        "itens": itens,
    }
