from decimal import Decimal, ROUND_HALF_UP

from schemas import PrecificacaoLote
from services import agora_iso


def calcular_preco_centavos(
    referencia_centavos: int,
    percentual: float,
    piso_centavos: int = 50,
    arredondamento_centavos: int = 10,
) -> int:
    """Calcula novo preço em centavos inteiros usando Decimal + ROUND_HALF_UP."""
    fator = Decimal("1") + (Decimal(str(percentual)) / Decimal("100"))
    novo_dec = (Decimal(referencia_centavos) * fator).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if arredondamento_centavos > 0:
        step = Decimal(arredondamento_centavos)
        novo_dec = (novo_dec / step).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * step
    novo = int(novo_dec)
    if piso_centavos > 0 and novo < piso_centavos:
        novo = piso_centavos
    return novo


def calcular_preco_lote_item(
    item: dict,
    modo: str,
    percentual: float = 0.0,
    valor_centavos: int = 0,
    piso_centavos: int = 50,
    arredondamento_centavos: int = 10,
) -> tuple[int | None, str | None, bool]:
    """Calcula preço em lote para 1 item; retorna (novo_centavos, motivo_sem_ref, atingiu_piso)."""
    piso = max(0, int(piso_centavos))
    if modo == "base_min":
        ref = item.get("min_preco_centavos")
        if not ref or ref <= 0:
            return None, "sem_min_myp", False
        bruto = calcular_preco_centavos(ref, percentual, 0, arredondamento_centavos)
    elif modo == "base_med":
        ref = item.get("med_preco_centavos")
        if not ref or ref <= 0:
            return None, "sem_med_myp", False
        bruto = calcular_preco_centavos(ref, percentual, 0, arredondamento_centavos)
    elif modo == "percentual_atual":
        ref = item.get("preco_venda_centavos")
        if not ref or ref <= 0:
            return None, "sem_preco_atual", False
        bruto = calcular_preco_centavos(ref, percentual, 0, arredondamento_centavos)
    elif modo == "delta_centavos":
        ref = item.get("preco_venda_centavos")
        if not ref or ref <= 0:
            return None, "sem_preco_atual", False
        bruto = int(ref) + int(valor_centavos)
    elif modo == "fixo_centavos":
        bruto = int(valor_centavos)
    else:
        raise ValueError(f"Modo de reprecificação inválido: {modo}")

    atingiu_piso = False
    novo = max(0, bruto)
    if piso > 0 and novo < piso:
        novo = piso
        atingiu_piso = True
    return novo, None, atingiu_piso


def desempatar_precos_irmas(conn, catalogo_ids: set[int], agora: str) -> int:
    """Evita colisão de preço entre linhas irmãs ativas da mesma variante comercial (+1 centavo)."""
    ids_limpos = sorted({int(cid) for cid in catalogo_ids if cid is not None})
    if not ids_limpos:
        return 0

    placeholders = ",".join("?" for _ in ids_limpos)
    rows = conn.execute(
        f"""
        SELECT id, catalogo_id, idioma, qualidade, raridade, status, preco_venda_centavos
        FROM estoque_itens
        WHERE catalogo_id IN ({placeholders})
          AND quantidade > 0
          AND preco_venda_centavos IS NOT NULL
          AND preco_venda_centavos > 0
        ORDER BY id ASC
        """,
        ids_limpos,
    ).fetchall()

    grupos: dict[tuple[int, str, str, str, str], list[dict]] = {}
    for r in rows:
        chave = (
            int(r["catalogo_id"]),
            (r["idioma"] or "").strip().lower(),
            (r["qualidade"] or "").strip().lower(),
            (r["raridade"] or "").strip().lower(),
            (r["status"] or "").strip().lower(),
        )
        grupos.setdefault(chave, []).append(dict(r))

    desempatados = 0
    for grupo in grupos.values():
        if len(grupo) < 2:
            continue
        usados: set[int] = set()
        for item in grupo:
            preco = int(item["preco_venda_centavos"])
            if preco in usados:
                novo = preco + 1
                while novo in usados:
                    novo += 1
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET preco_venda_centavos = ?, sincronizado_myp = 0, atualizado_em = ?
                    WHERE id = ?
                    """,
                    (novo, agora, item["id"]),
                )
                usados.add(novo)
                desempatados += 1
            else:
                usados.add(preco)

    return desempatados


def aplicar_precificacao_lote(conn, colecao_id: int, body: PrecificacaoLote) -> dict:
    """Calcula e aplica preço de venda em lote usando Decimal e centavos inteiros."""
    col_ref = "min_preco_centavos" if body.base == "min" else "med_preco_centavos"
    agora = agora_iso()
    atualizados = 0
    sem_referencia = 0
    catalogo_ids: set[int] = set()

    sql = f"""
        SELECT e.id, e.catalogo_id, e.preco_venda_centavos, cat.{col_ref} AS ref_preco
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        WHERE cat.colecao_id = ? AND e.quantidade > 0
    """
    if body.escopo == "sem_preco":
        sql += " AND (e.preco_venda_centavos IS NULL OR e.preco_venda_centavos <= 0)"

    rows = conn.execute(sql, (colecao_id,)).fetchall()
    for r in rows:
        ref = r["ref_preco"]
        if not ref or ref <= 0:
            sem_referencia += 1
            continue
        novo = calcular_preco_centavos(
            ref, body.percentual, body.piso_centavos, body.arredondamento_centavos
        )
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
