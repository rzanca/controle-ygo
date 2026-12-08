from decimal import Decimal, ROUND_HALF_UP

from schemas import PrecificacaoLote
from services import agora_iso


def calcular_preco_centavos(
    ref_centavos: int,
    percentual: float,
    piso_centavos: int,
    arredondamento_centavos: int,
) -> int:
    """Calcula novo preço em centavos inteiros usando Decimal a partir de uma referência."""
    fator = Decimal("1") + (Decimal(str(percentual)) / Decimal("100"))
    novo = int((Decimal(ref_centavos) * fator).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if arredondamento_centavos > 0:
        step = arredondamento_centavos
        novo = int(((novo + step // 2) // step) * step)
    if piso_centavos > 0 and novo < piso_centavos:
        novo = piso_centavos
    return novo


def aplicar_precificacao_lote(conn, colecao_id: int, body: PrecificacaoLote) -> dict:
    """Calcula e aplica preço de venda em lote usando Decimal e centavos inteiros."""
    col_ref = "min_preco_centavos" if body.base == "min" else "med_preco_centavos"
    agora = agora_iso()
    atualizados = 0
    sem_referencia = 0

    sql = f"""
        SELECT e.id, e.preco_venda_centavos, cat.{col_ref} AS ref_preco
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

    return {"atualizados": atualizados, "sem_referencia": sem_referencia}
