from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

import database


def _gerar_meses(ref_date: date, total_meses: int) -> list[str]:
    ano, mes = ref_date.year, ref_date.month
    lista = []
    for _ in range(total_meses):
        lista.append(f"{ano:04d}-{mes:02d}")
        mes -= 1
        if mes == 0:
            mes, ano = 12, ano - 1
    lista.reverse()
    return lista


def calcular_rateio_compra(
    itens: list[dict],
    frete_centavos: int = 0,
    desconto_centavos: int = 0,
) -> tuple[int, list[dict]]:
    """
    Calcula o valor total e rateia frete/desconto proporcionalmente ao valor de cada item
    usando Decimal + ROUND_HALF_UP, ajustando o resto de centavos no último item.
    """
    frete = int(frete_centavos or 0)
    desconto = int(desconto_centavos or 0)
    if not itens:
        return max(0, frete - desconto), []

    subtotal = sum(max(0, int(it.get("valor_centavos") or 0)) for it in itens)
    valor_total = max(0, subtotal + frete - desconto)

    resultado = []
    acumulado = 0
    n = len(itens)
    for idx, it in enumerate(itens):
        item_out = dict(it)
        val_item = max(0, int(it.get("valor_centavos") or 0))
        if idx == n - 1:
            efetivo = max(0, valor_total - acumulado)
        elif subtotal > 0:
            prop = (Decimal(valor_total) * Decimal(val_item)) / Decimal(subtotal)
            efetivo = int(prop.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            acumulado += efetivo
        else:
            prop = Decimal(valor_total) / Decimal(n)
            efetivo = int(prop.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            acumulado += efetivo
        item_out["custo_efetivo_centavos"] = efetivo
        resultado.append(item_out)
    return valor_total, resultado


def _normalizar_jogo_compra(conn, jogo_raw: str | None, itens: list[dict], colecao_id_pai: int | None) -> str:
    j = str(jogo_raw or "").strip().upper()
    if j in ("YGO", "PKM", "MISTO"):
        return j
    col_ids = {int(it["colecao_id"]) for it in itens if it.get("colecao_id")}
    if colecao_id_pai:
        col_ids.add(int(colecao_id_pai))
    if not col_ids:
        return "YGO"
    placeholders = ",".join("?" for _ in col_ids)
    jogos = {
        (r["jogo"] or "YGO").upper()
        for r in conn.execute(f"SELECT jogo FROM colecoes WHERE id IN ({placeholders})", list(col_ids)).fetchall()
    }
    if len(jogos) > 1:
        return "MISTO"
    return next(iter(jogos), "YGO")


def calcular_investido_por_colecao(conn) -> dict[int, int]:
    """Soma o investimento real por coleção considerando rateio de frete/desconto dos itens filhos."""
    compras = conn.execute(
        "SELECT id, colecao_id, valor_total_centavos, frete_centavos, desconto_centavos FROM compras_lotes"
    ).fetchall()
    itens_rows = conn.execute(
        "SELECT compra_id, colecao_id, valor_centavos FROM compra_itens ORDER BY id ASC"
    ).fetchall()

    itens_por_compra: dict[int, list[dict]] = {}
    for ir in itens_rows:
        itens_por_compra.setdefault(ir["compra_id"], []).append(dict(ir))

    investido: dict[int, int] = {}
    for cp in compras:
        filhos = itens_por_compra.get(cp["id"])
        if filhos:
            _, rateados = calcular_rateio_compra(
                filhos,
                cp["frete_centavos"] or 0,
                cp["desconto_centavos"] or 0,
            )
            for it in rateados:
                cid = it.get("colecao_id")
                if cid is not None:
                    investido[int(cid)] = investido.get(int(cid), 0) + int(it["custo_efetivo_centavos"])
        elif cp["colecao_id"] is not None:
            cid = int(cp["colecao_id"])
            investido[cid] = investido.get(cid, 0) + int(cp["valor_total_centavos"] or 0)
    return investido


def listar_compras_enriquecidas(
    conn,
    mes: str = "",
    colecao_id: int | None = None,
    tipo: str = "",
    jogo: str = "",
    q: str = "",
) -> list[dict]:
    conds = []
    params: list = []
    if mes.strip():
        conds.append("cp.data LIKE ?")
        params.append(f"{mes.strip()}%")
    if colecao_id is not None:
        conds.append("(cp.colecao_id = ? OR EXISTS (SELECT 1 FROM compra_itens ci WHERE ci.compra_id = cp.id AND ci.colecao_id = ?))")
        params.extend([colecao_id, colecao_id])
    if tipo.strip():
        conds.append("UPPER(cp.tipo) = ?")
        params.append(tipo.strip().upper())
    if jogo.strip():
        conds.append("UPPER(COALESCE(NULLIF(cp.jogo, ''), 'YGO')) = ?")
        params.append(jogo.strip().upper())
    if q.strip():
        termo = f"%{q.strip()}%"
        conds.append(
            "(cp.descricao LIKE ? OR cp.fornecedor LIKE ? OR cp.observacao LIKE ? OR EXISTS (SELECT 1 FROM compra_itens ci WHERE ci.compra_id = cp.id AND ci.descricao LIKE ?))"
        )
        params.extend([termo, termo, termo, termo])

    where_sql = ("WHERE " + " AND ".join(conds)) if conds else ""
    rows = conn.execute(
        f"""
        SELECT cp.*, c.nome_exibicao AS colecao_nome
        FROM compras_lotes cp
        LEFT JOIN colecoes c ON c.id = cp.colecao_id
        {where_sql}
        ORDER BY cp.data DESC, cp.id DESC
        """,
        params,
    ).fetchall()
    if not rows:
        return []

    compra_ids = [r["id"] for r in rows]
    ph = ",".join("?" for _ in compra_ids)
    itens_rows = conn.execute(
        f"""
        SELECT ci.*, c.nome_exibicao AS colecao_nome
        FROM compra_itens ci
        LEFT JOIN colecoes c ON c.id = ci.colecao_id
        WHERE ci.compra_id IN ({ph})
        ORDER BY ci.id ASC
        """,
        compra_ids,
    ).fetchall()
    itens_map: dict[int, list[dict]] = {}
    for ir in itens_rows:
        itens_map.setdefault(ir["compra_id"], []).append(dict(ir))

    out = []
    for r in rows:
        d = dict(r)
        filhos = itens_map.get(d["id"], [])
        if filhos:
            _, rateados = calcular_rateio_compra(
                filhos,
                d.get("frete_centavos") or 0,
                d.get("desconto_centavos") or 0,
            )
            d["itens"] = rateados
        else:
            d["itens"] = []
        out.append(d)
    return out


def _inserir_itens_compra(conn, compra_id: int, itens: list[dict]) -> None:
    for it in itens:
        conn.execute(
            """
            INSERT INTO compra_itens (compra_id, colecao_id, descricao, quantidade, valor_centavos)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                compra_id,
                it.get("colecao_id"),
                str(it.get("descricao") or "").strip(),
                max(1, int(it.get("quantidade") or 1)),
                max(0, int(it.get("valor_centavos") or 0)),
            ),
        )


def criar_compra_completa(conn, body) -> dict:
    itens_raw = [it.model_dump() for it in (body.itens or [])]
    if itens_raw:
        valor_total, _ = calcular_rateio_compra(itens_raw, body.frete_centavos, body.desconto_centavos)
        col_id_pai = body.colecao_id
        if col_id_pai is None:
            cids = [it["colecao_id"] for it in itens_raw if it.get("colecao_id") is not None]
            if len(set(cids)) == 1:
                col_id_pai = cids[0]
    else:
        if body.valor_total_centavos is None:
            raise ValueError("Informe valor_total_centavos ou ao menos um item.")
        valor_total = max(0, int(body.valor_total_centavos))
        col_id_pai = body.colecao_id

    jogo = _normalizar_jogo_compra(conn, body.jogo, itens_raw, col_id_pai)
    cur = conn.execute(
        """
        INSERT INTO compras_lotes
            (data, tipo, descricao, colecao_id, valor_total_centavos, observacao, fornecedor, frete_centavos, desconto_centavos, jogo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            body.data,
            body.tipo,
            body.descricao,
            col_id_pai,
            valor_total,
            body.observacao,
            body.fornecedor,
            int(body.frete_centavos or 0),
            int(body.desconto_centavos or 0),
            jogo,
        ),
    )
    compra_id = cur.lastrowid
    if itens_raw:
        _inserir_itens_compra(conn, compra_id, itens_raw)
    return {"id": compra_id, "valor_total_centavos": valor_total}


def atualizar_compra_completa(conn, compra_id: int, body) -> dict | None:
    atual = conn.execute("SELECT * FROM compras_lotes WHERE id = ?", (compra_id,)).fetchone()
    if not atual:
        return None

    data = body.data if body.data is not None else atual["data"]
    tipo = body.tipo if body.tipo is not None else atual["tipo"]
    descricao = body.descricao if body.descricao is not None else atual["descricao"]
    observacao = body.observacao if body.observacao is not None else (atual["observacao"] or "")
    fornecedor = body.fornecedor if body.fornecedor is not None else (atual["fornecedor"] or "")
    frete = body.frete_centavos if body.frete_centavos is not None else (atual["frete_centavos"] or 0)
    desconto = body.desconto_centavos if body.desconto_centavos is not None else (atual["desconto_centavos"] or 0)

    if body.itens is not None:
        itens_raw = [it.model_dump() for it in body.itens]
    else:
        itens_raw = [
            dict(r)
            for r in conn.execute(
                "SELECT colecao_id, descricao, quantidade, valor_centavos FROM compra_itens WHERE compra_id = ? ORDER BY id ASC",
                (compra_id,),
            ).fetchall()
        ]

    col_id_pai = body.colecao_id if "colecao_id" in body.model_fields_set else atual["colecao_id"]
    if itens_raw:
        valor_total, _ = calcular_rateio_compra(itens_raw, frete, desconto)
        if col_id_pai is None:
            cids = [it["colecao_id"] for it in itens_raw if it.get("colecao_id") is not None]
            if len(set(cids)) == 1:
                col_id_pai = cids[0]
    else:
        valor_total = body.valor_total_centavos if body.valor_total_centavos is not None else atual["valor_total_centavos"]

    jogo_base = body.jogo if body.jogo is not None else (atual["jogo"] or "YGO")
    jogo = _normalizar_jogo_compra(conn, jogo_base, itens_raw, col_id_pai)

    if conn.in_transaction:
        conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            """
            UPDATE compras_lotes
            SET data = ?, tipo = ?, descricao = ?, colecao_id = ?, valor_total_centavos = ?,
                observacao = ?, fornecedor = ?, frete_centavos = ?, desconto_centavos = ?, jogo = ?
            WHERE id = ?
            """,
            (data, tipo, descricao, col_id_pai, valor_total, observacao, fornecedor, frete, desconto, jogo, compra_id),
        )
        if body.itens is not None:
            conn.execute("DELETE FROM compra_itens WHERE compra_id = ?", (compra_id,))
            if itens_raw:
                _inserir_itens_compra(conn, compra_id, itens_raw)
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return listar_compras_enriquecidas(conn, q="", colecao_id=None) and next(
        (c for c in listar_compras_enriquecidas(conn) if c["id"] == compra_id),
        {"id": compra_id},
    )


def duplicar_compra(conn, compra_id: int, nova_data: str | None = None) -> dict | None:
    atual = conn.execute("SELECT * FROM compras_lotes WHERE id = ?", (compra_id,)).fetchone()
    if not atual:
        return None
    data_str = (nova_data or "").strip() or datetime.now().strftime("%Y-%m-%d")
    itens = [
        dict(r)
        for r in conn.execute(
            "SELECT colecao_id, descricao, quantidade, valor_centavos FROM compra_itens WHERE compra_id = ? ORDER BY id ASC",
            (compra_id,),
        ).fetchall()
    ]
    cur = conn.execute(
        """
        INSERT INTO compras_lotes
            (data, tipo, descricao, colecao_id, valor_total_centavos, observacao, fornecedor, frete_centavos, desconto_centavos, jogo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data_str,
            atual["tipo"],
            atual["descricao"],
            atual["colecao_id"],
            atual["valor_total_centavos"],
            atual["observacao"] or "",
            atual["fornecedor"] or "",
            atual["frete_centavos"] or 0,
            atual["desconto_centavos"] or 0,
            atual["jogo"] or "YGO",
        ),
    )
    novo_id = cur.lastrowid
    if itens:
        _inserir_itens_compra(conn, novo_id, itens)
    return {"id": novo_id}


def obter_resumo_graficos_financeiro(conn, meses: int = 6) -> dict:
    total_meses = max(3, min(12, int(meses)))
    meses_lista = _gerar_meses(date.today(), total_meses)
    mes_ini, mes_fim = meses_lista[0], meses_lista[-1]

    compras_mes = {
        r["mes"]: int(r["total"])
        for r in conn.execute(
            "SELECT SUBSTR(data, 1, 7) AS mes, COALESCE(SUM(valor_total_centavos), 0) AS total FROM compras_lotes WHERE SUBSTR(data, 1, 7) BETWEEN ? AND ? GROUP BY SUBSTR(data, 1, 7)",
            (mes_ini, mes_fim),
        ).fetchall()
    }
    despesas_mes = {
        r["mes"]: int(r["total"])
        for r in conn.execute(
            "SELECT SUBSTR(data, 1, 7) AS mes, COALESCE(SUM(valor_centavos), 0) AS total FROM despesas_operacionais WHERE SUBSTR(data, 1, 7) BETWEEN ? AND ? GROUP BY SUBSTR(data, 1, 7)",
            (mes_ini, mes_fim),
        ).fetchall()
    }
    serie_mensal = [
        {
            "mes": m,
            "compras_centavos": compras_mes.get(m, 0),
            "despesas_centavos": despesas_mes.get(m, 0),
        }
        for m in meses_lista
    ]

    despesas_categorias = [
        dict(r)
        for r in conn.execute(
            """
            SELECT categoria, COUNT(*) AS qtd, COALESCE(SUM(valor_centavos), 0) AS total_centavos
            FROM despesas_operacionais
            GROUP BY categoria
            ORDER BY total_centavos DESC, categoria ASC
            """
        ).fetchall()
    ]
    compras_tipos = [
        dict(r)
        for r in conn.execute(
            """
            SELECT tipo, COALESCE(NULLIF(jogo, ''), 'YGO') AS jogo, COUNT(*) AS qtd, COALESCE(SUM(valor_total_centavos), 0) AS total_centavos
            FROM compras_lotes
            GROUP BY tipo, COALESCE(NULLIF(jogo, ''), 'YGO')
            ORDER BY total_centavos DESC
            """
        ).fetchall()
    ]

    return {
        "serie_mensal": serie_mensal,
        "despesas_por_categoria": despesas_categorias,
        "compras_por_tipo": compras_tipos,
    }
