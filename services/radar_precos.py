from decimal import Decimal, ROUND_HALF_UP

import database
from services import agora_iso
from services.precificacao import calcular_preco_centavos, desempatar_precos_irmas


def analisar_defasagem_precos(
    conn,
    limite_abaixo_pct: float = 10.0,
    limite_acima_pct: float = 30.0,
    colecao_id: int | None = None,
    jogo: str = "",
) -> dict:
    """Cruza preço de venda vs. Mín MYP no estoque ativo e aponta defasagens."""
    sql = """
        SELECT
            e.id,
            cat.colecao_id,
            c.nome_exibicao AS colecao_nome,
            COALESCE(NULLIF(c.jogo, ''), 'YGO') AS colecao_jogo,
            cat.codigo,
            cat.nome,
            e.idioma,
            e.qualidade,
            e.raridade,
            e.observacao,
            e.quantidade,
            cat.min_preco_centavos,
            cat.med_preco_centavos,
            e.preco_venda_centavos,
            e.sincronizado_myp,
            e.ja_no_myp
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        WHERE e.quantidade > 0
          AND e.preco_venda_centavos > 0
          AND cat.min_preco_centavos > 0
    """
    params: list = []
    if colecao_id is not None:
        sql += " AND cat.colecao_id = ?"
        params.append(colecao_id)
    jogo_norm = database.normalizar_jogo(jogo)
    if jogo_norm:
        sql += " AND c.jogo = ?"
        params.append(jogo_norm)

    rows = conn.execute(sql, params).fetchall()

    lim_abaixo = -abs(Decimal(str(limite_abaixo_pct)))
    lim_acima = abs(Decimal(str(limite_acima_pct)))

    itens = []
    qtd_abaixo = 0
    qtd_acima = 0
    diferenca_potencial_centavos = 0

    for r in rows:
        preco = int(r["preco_venda_centavos"])
        min_p = int(r["min_preco_centavos"])
        diff_dec = (Decimal(preco - min_p) * Decimal("100")) / Decimal(min_p)

        if diff_dec <= lim_abaixo:
            alerta = "ABAIXO"
            qtd_abaixo += 1
            diferenca_potencial_centavos += (min_p - preco) * int(r["quantidade"])
        elif diff_dec >= lim_acima:
            alerta = "ACIMA"
            qtd_acima += 1
        else:
            continue

        diff_pct = float(diff_dec.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        variante = " / ".join(p for p in (r["idioma"], r["qualidade"], r["raridade"]) if p)

        itens.append({
            "id": r["id"],
            "colecao_id": r["colecao_id"],
            "colecao_nome": r["colecao_nome"],
            "colecao_jogo": r["colecao_jogo"],
            "codigo": r["codigo"],
            "nome": r["nome"],
            "variante": variante,
            "observacao": r["observacao"] or "",
            "quantidade": r["quantidade"],
            "min_preco_centavos": min_p,
            "med_preco_centavos": r["med_preco_centavos"],
            "preco_venda_centavos": preco,
            "sincronizado_myp": r["sincronizado_myp"],
            "ja_no_myp": r["ja_no_myp"],
            "diff_pct": diff_pct,
            "alerta": alerta,
        })

    itens.sort(
        key=lambda x: (
            0 if x["alerta"] == "ABAIXO" else 1,
            x["diff_pct"] if x["alerta"] == "ABAIXO" else -x["diff_pct"],
            x["codigo"] or "",
            x["id"],
        )
    )

    return {
        "resumo": {
            "total_analisados": len(rows),
            "qtd_abaixo": qtd_abaixo,
            "qtd_acima": qtd_acima,
            "diferenca_potencial_centavos": diferenca_potencial_centavos,
        },
        "itens": itens,
    }


def aplicar_reprecificacao_seletiva(
    conn,
    itens_ids: list[int],
    base: str,
    percentual: float,
    piso_centavos: int,
    arredondamento_centavos: int,
) -> dict:
    """Recalcula apenas os itens selecionados e marca como pendentes para envio no MYP."""
    ids_unicos = list(dict.fromkeys(int(i) for i in itens_ids))
    if not ids_unicos:
        return {"atualizados": 0, "sem_referencia": 0, "desempatados": 0}

    col_ref = "min_preco_centavos" if base == "min" else "med_preco_centavos"
    placeholders = ",".join("?" for _ in ids_unicos)
    rows = conn.execute(
        f"""
        SELECT e.id, e.catalogo_id, cat.{col_ref} AS ref_preco
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        WHERE e.id IN ({placeholders})
        """,
        ids_unicos,
    ).fetchall()

    agora = agora_iso()
    atualizados = 0
    sem_referencia = 0
    catalogo_ids: set[int] = set()

    for r in rows:
        ref = r["ref_preco"]
        if not ref or ref <= 0:
            sem_referencia += 1
            continue
        novo = calcular_preco_centavos(ref, percentual, piso_centavos, arredondamento_centavos)
        conn.execute(
            """
            UPDATE estoque_itens
            SET preco_venda_centavos = ?, precificado_auto = 1, sincronizado_myp = 0, atualizado_em = ?
            WHERE id = ?
            """,
            (novo, agora, r["id"]),
        )
        atualizados += 1
        catalogo_ids.add(int(r["catalogo_id"]))

    desempatados = desempatar_precos_irmas(conn, catalogo_ids, agora)
    return {
        "atualizados": atualizados,
        "sem_referencia": sem_referencia,
        "desempatados": desempatados,
    }
