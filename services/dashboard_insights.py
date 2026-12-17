from datetime import date
from decimal import Decimal, ROUND_HALF_UP

import database
from services.radar_precos import analisar_defasagem_precos


def _parse_date(valor: str | None, fallback: date) -> date:
    if not valor:
        return fallback
    try:
        return date.fromisoformat(str(valor).strip()[:10])
    except ValueError:
        return fallback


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


def _coletar_alertas(conn, ref_date: date, dias_defasagem: int, jogo: str = "") -> dict:
    ref_str = ref_date.isoformat()
    jogo_norm = database.normalizar_jogo(jogo)
    where_jogo = "WHERE c.jogo = ?" if jogo_norm else ""
    params_jogo = (jogo_norm,) if jogo_norm else ()

    radar = analisar_defasagem_precos(conn, limite_abaixo_pct=10.0, limite_acima_pct=30.0, jogo=jogo_norm)
    radar_abaixo = sum(1 for it in radar["itens"] if it.get("alerta") == "ABAIXO")

    reservas_vencidas = conn.execute(
        "SELECT COUNT(*) FROM reservas WHERE status = 'ATIVA' AND valido_ate < ?",
        (ref_str,),
    ).fetchone()[0]

    est = conn.execute(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN e.quantidade > 0 AND (e.preco_venda_centavos IS NULL OR e.preco_venda_centavos <= 0) THEN 1 ELSE 0 END), 0) AS sem_preco,
            COALESCE(SUM(CASE WHEN e.quantidade > 0 AND TRIM(COALESCE(e.observacao, '')) = '' THEN 1 ELSE 0 END), 0) AS sem_pasta,
            COALESCE(SUM(CASE WHEN e.sincronizado_myp = 0 AND (e.quantidade > 0 OR e.ja_no_myp = 1) THEN 1 ELSE 0 END), 0) AS pendentes_myp
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        {where_jogo}
        """,
        params_jogo,
    ).fetchone()

    rows_col = conn.execute(
        f"""
        SELECT c.id, c.nome_exibicao, c.ultima_cotacao_em
        FROM colecoes c
        JOIN catalogo_cartas cat ON cat.colecao_id = c.id
        JOIN estoque_itens e ON e.catalogo_id = cat.id
        {where_jogo}
        GROUP BY c.id
        HAVING COALESCE(SUM(e.quantidade), 0) > 0
        ORDER BY c.nome_exibicao ASC
        """,
        params_jogo,
    ).fetchall()

    colecoes_antigas = []
    for r in rows_col:
        ult = (r["ultima_cotacao_em"] or "").strip()
        dias = None
        if ult:
            try:
                dias = max(0, (ref_date - date.fromisoformat(ult[:10])).days)
            except ValueError:
                dias = None
        if dias is None or dias > dias_defasagem:
            colecoes_antigas.append({
                "id": r["id"],
                "nome_exibicao": r["nome_exibicao"],
                "ultima_cotacao_em": ult,
                "dias": dias,
            })

    return {
        "radar_abaixo": int(radar_abaixo),
        "reservas_vencidas": int(reservas_vencidas),
        "sem_preco": int(est["sem_preco"]),
        "sem_pasta": int(est["sem_pasta"]),
        "pendentes_myp": int(est["pendentes_myp"]),
        "colecoes_cotacao_antiga": {"total": len(colecoes_antigas), "colecoes": colecoes_antigas},
    }


def _coletar_faixas_preco(conn, jogo: str = "") -> list[dict]:
    jogo_norm = database.normalizar_jogo(jogo)
    where_extra = " AND c.jogo = ?" if jogo_norm else ""
    params = (jogo_norm,) if jogo_norm else ()
    faixas = [
        {"chave": "alto", "label": "Acima de R$ 30", "skus": 0, "unidades": 0, "valor_centavos": 0, "pct_capital": 0.0},
        {"chave": "medio_alto", "label": "R$ 10,01 a R$ 30", "skus": 0, "unidades": 0, "valor_centavos": 0, "pct_capital": 0.0},
        {"chave": "medio_baixo", "label": "R$ 2,01 a R$ 10", "skus": 0, "unidades": 0, "valor_centavos": 0, "pct_capital": 0.0},
        {"chave": "bulk", "label": "Bulk até R$ 2", "skus": 0, "unidades": 0, "valor_centavos": 0, "pct_capital": 0.0},
        {"chave": "sem_preco", "label": "Sem preço", "skus": 0, "unidades": 0, "valor_centavos": 0, "pct_capital": 0.0},
    ]
    por_chave = {f["chave"]: f for f in faixas}
    total_precificado = 0

    for r in conn.execute(
        f"""
        SELECT e.quantidade, e.preco_venda_centavos
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        WHERE e.quantidade > 0 {where_extra}
        """,
        params,
    ):
        qtd = int(r["quantidade"] or 0)
        preco = r["preco_venda_centavos"]
        if preco is None or preco <= 0:
            chave, val = "sem_preco", 0
        elif preco > 3000:
            chave, val = "alto", qtd * int(preco)
        elif preco >= 1001:
            chave, val = "medio_alto", qtd * int(preco)
        elif preco >= 201:
            chave, val = "medio_baixo", qtd * int(preco)
        else:
            chave, val = "bulk", qtd * int(preco)

        b = por_chave[chave]
        b["skus"] += 1
        b["unidades"] += qtd
        b["valor_centavos"] += val
        total_precificado += val

    if total_precificado > 0:
        total_dec = Decimal(total_precificado)
        for f in faixas:
            if f["valor_centavos"] > 0:
                f["pct_capital"] = float(((Decimal(f["valor_centavos"]) * Decimal("100")) / total_dec).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    return faixas


def _coletar_aging(conn, ref_date: date, jogo: str = "") -> list[dict]:
    jogo_norm = database.normalizar_jogo(jogo)
    where_extra = " AND c.jogo = ?" if jogo_norm else ""
    params = (ref_date.isoformat(), jogo_norm) if jogo_norm else (ref_date.isoformat(),)
    buckets = [
        {"chave": "0_30", "label": "0–30 dias", "skus": 0, "unidades": 0, "valor_centavos": 0},
        {"chave": "31_90", "label": "31–90 dias", "skus": 0, "unidades": 0, "valor_centavos": 0},
        {"chave": "90_mais", "label": "90+ dias", "skus": 0, "unidades": 0, "valor_centavos": 0},
    ]
    por_chave = {b["chave"]: b for b in buckets}
    rows = conn.execute(
        f"""
        WITH ult_venda AS (
            SELECT vi.estoque_item_id, MAX(v.data) AS ultima_venda_em
            FROM venda_itens vi
            JOIN vendas v ON v.id = vi.venda_id
            GROUP BY vi.estoque_item_id
        )
        SELECT
            e.quantidade,
            e.preco_venda_centavos,
            COALESCE(NULLIF(uv.ultima_venda_em, ''), NULLIF(e.entrada_estoque_em, ''), NULLIF(e.atualizado_em, ''), ?) AS ref_item
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        LEFT JOIN ult_venda uv ON uv.estoque_item_id = e.id
        WHERE e.quantidade > 0 {where_extra}
        """,
        params,
    ).fetchall()

    for r in rows:
        qtd = int(r["quantidade"] or 0)
        preco = int(r["preco_venda_centavos"] or 0)
        dias = max(0, (ref_date - _parse_date(r["ref_item"], ref_date)).days)
        chave = "0_30" if dias <= 30 else ("31_90" if dias <= 90 else "90_mais")
        b = por_chave[chave]
        b["skus"] += 1
        b["unidades"] += qtd
        b["valor_centavos"] += qtd * preco if preco > 0 else 0
    return buckets


def _coletar_serie_mensal(conn, ref_date: date, total_meses: int) -> list[dict]:
    meses_lista = _gerar_meses(ref_date, total_meses)
    mes_ini, mes_fim = meses_lista[0], meses_lista[-1]

    vendas_map = {
        r["mes"]: (int(r["bruto"]), int(r["liquido"]))
        for r in conn.execute(
            """
            SELECT SUBSTR(data, 1, 7) AS mes,
                   COALESCE(SUM(subtotal_cartas_centavos - desconto_centavos), 0) AS bruto,
                   COALESCE(SUM(liquido_centavos), 0) AS liquido
            FROM vendas
            WHERE SUBSTR(data, 1, 7) BETWEEN ? AND ?
            GROUP BY SUBSTR(data, 1, 7)
            """,
            (mes_ini, mes_fim),
        )
    }
    compras_map = {
        r["mes"]: int(r["total"])
        for r in conn.execute(
            "SELECT SUBSTR(data, 1, 7) AS mes, COALESCE(SUM(valor_total_centavos), 0) AS total FROM compras_lotes WHERE SUBSTR(data, 1, 7) BETWEEN ? AND ? GROUP BY SUBSTR(data, 1, 7)",
            (mes_ini, mes_fim),
        )
    }
    desp_map = {
        r["mes"]: int(r["total"])
        for r in conn.execute(
            "SELECT SUBSTR(data, 1, 7) AS mes, COALESCE(SUM(valor_centavos), 0) AS total FROM despesas_operacionais WHERE SUBSTR(data, 1, 7) BETWEEN ? AND ? GROUP BY SUBSTR(data, 1, 7)",
            (mes_ini, mes_fim),
        )
    }

    serie = []
    for m in meses_lista:
        bruto, liq_vendas = vendas_map.get(m, (0, 0))
        saidas = compras_map.get(m, 0) + desp_map.get(m, 0)
        serie.append({
            "mes": m,
            "faturamento_bruto_centavos": bruto,
            "liquido_vendas_centavos": liq_vendas,
            "saidas_centavos": saidas,
            "liquido_caixa_centavos": liq_vendas - saidas,
        })
    return serie


def obter_dashboard_insights(conn, meses: int = 6, dias_defasagem: int = 30, data_ref: str | None = None, jogo: str = "") -> dict:
    """Agrega alertas acionáveis, concentração de capital, aging e série mensal."""
    ref_date = _parse_date(data_ref, date.today())
    total_meses = max(3, min(12, int(meses)))
    dias_def = max(1, int(dias_defasagem))
    jogo_norm = database.normalizar_jogo(jogo)
    return {
        "data_ref": ref_date.isoformat(),
        "alertas": _coletar_alertas(conn, ref_date, dias_def, jogo=jogo_norm),
        "faixas_preco": _coletar_faixas_preco(conn, jogo=jogo_norm),
        "aging": _coletar_aging(conn, ref_date, jogo=jogo_norm),
        "serie_mensal": _coletar_serie_mensal(conn, ref_date, total_meses),
    }
