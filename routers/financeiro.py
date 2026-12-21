import io
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

import database
from schemas import (
    CompraCreate,
    CompraDuplicarIn,
    CompraUpdate,
    DespesaCreate,
    DespesaDuplicarIn,
    DespesaUpdate,
)
from services import compras as compras_svc
from services import relatorio_mensal
from services.dashboard_insights import obter_dashboard_insights

router = APIRouter()


@router.get("/api/compras")
def listar_compras(
    mes: str = Query(""),
    colecao_id: Optional[int] = Query(None),
    tipo: str = Query(""),
    jogo: str = Query(""),
    q: str = Query(""),
):
    with database.get_conn() as conn:
        return compras_svc.listar_compras_enriquecidas(
            conn, mes=mes, colecao_id=colecao_id, tipo=tipo, jogo=jogo, q=q
        )


@router.post("/api/compras")
def criar_compra(body: CompraCreate):
    with database.get_conn() as conn:
        try:
            return compras_svc.criar_compra_completa(conn, body)
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@router.patch("/api/compras/{compra_id}")
def atualizar_compra(compra_id: int, body: CompraUpdate):
    with database.get_conn() as conn:
        atualizada = compras_svc.atualizar_compra_completa(conn, compra_id, body)
        if not atualizada:
            raise HTTPException(404, "Compra não encontrada.")
        return atualizada


@router.post("/api/compras/{compra_id}/duplicar")
def duplicar_compra(compra_id: int, body: Optional[CompraDuplicarIn] = None):
    with database.get_conn() as conn:
        res = compras_svc.duplicar_compra(conn, compra_id, body.data if body else None)
        if not res:
            raise HTTPException(404, "Compra não encontrada.")
        return res


@router.delete("/api/compras/{compra_id}")
def excluir_compra(compra_id: int):
    with database.get_conn() as conn:
        conn.execute("DELETE FROM compras_lotes WHERE id = ?", (compra_id,))
    return {"ok": True}


@router.get("/api/despesas")
def listar_despesas(mes: str = Query(""), categoria: str = Query(""), q: str = Query("")):
    conds = []
    params = []
    if mes.strip():
        conds.append("data LIKE ?")
        params.append(f"{mes.strip()}%")
    if categoria.strip():
        conds.append("UPPER(categoria) = ?")
        params.append(categoria.strip().upper())
    if q.strip():
        conds.append("descricao LIKE ?")
        params.append(f"%{q.strip()}%")
    where_sql = ("WHERE " + " AND ".join(conds)) if conds else ""
    with database.get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM despesas_operacionais {where_sql} ORDER BY data DESC, id DESC",
            params,
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/api/despesas")
def criar_despesa(body: DespesaCreate):
    with database.get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO despesas_operacionais (data, categoria, descricao, valor_centavos) VALUES (?, ?, ?, ?)",
            (body.data, body.categoria, body.descricao, body.valor_centavos),
        )
        return {"id": cur.lastrowid}


@router.patch("/api/despesas/{despesa_id}")
def atualizar_despesa(despesa_id: int, body: DespesaUpdate):
    with database.get_conn() as conn:
        atual = conn.execute("SELECT * FROM despesas_operacionais WHERE id = ?", (despesa_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Despesa não encontrada.")
        campos = []
        params = []
        for attr in ("data", "categoria", "descricao", "valor_centavos"):
            val = getattr(body, attr)
            if val is not None:
                campos.append(f"{attr} = ?")
                params.append(val)
        if campos:
            params.append(despesa_id)
            conn.execute(f"UPDATE despesas_operacionais SET {', '.join(campos)} WHERE id = ?", params)
        nova = conn.execute("SELECT * FROM despesas_operacionais WHERE id = ?", (despesa_id,)).fetchone()
        return dict(nova)


@router.post("/api/despesas/{despesa_id}/duplicar")
def duplicar_despesa(despesa_id: int, body: Optional[DespesaDuplicarIn] = None):
    with database.get_conn() as conn:
        atual = conn.execute("SELECT * FROM despesas_operacionais WHERE id = ?", (despesa_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Despesa não encontrada.")
        data_str = (body.data if body and body.data else "").strip() or datetime.now().strftime("%Y-%m-%d")
        cur = conn.execute(
            "INSERT INTO despesas_operacionais (data, categoria, descricao, valor_centavos) VALUES (?, ?, ?, ?)",
            (data_str, atual["categoria"], atual["descricao"], atual["valor_centavos"]),
        )
        return {"id": cur.lastrowid}


@router.delete("/api/despesas/{despesa_id}")
def excluir_despesa(despesa_id: int):
    with database.get_conn() as conn:
        conn.execute("DELETE FROM despesas_operacionais WHERE id = ?", (despesa_id,))
    return {"ok": True}


@router.get("/api/financeiro/resumo-graficos")
def resumo_graficos_financeiro(meses: int = Query(6, ge=3, le=12)):
    with database.get_conn() as conn:
        return compras_svc.obter_resumo_graficos_financeiro(conn, meses=meses)


@router.get("/api/dashboard")
def dashboard(mes: str = Query(""), jogo: str = Query("")):
    filtro_data = f"{mes}%" if mes else "%"
    jogo_norm = database.normalizar_jogo(jogo)
    where_jogo = "WHERE c.jogo = ?" if jogo_norm else ""
    params_jogo = (jogo_norm,) if jogo_norm else ()
    with database.get_conn() as conn:
        v = conn.execute(
            """
            SELECT
                COUNT(*) AS qtd_vendas,
                COALESCE(SUM(subtotal_cartas_centavos - desconto_centavos), 0) AS bruto_total,
                COALESCE(SUM(CASE WHEN canal = 'MYP' THEN subtotal_cartas_centavos - desconto_centavos ELSE 0 END), 0) AS bruto_myp,
                COALESCE(SUM(CASE WHEN canal = 'PRESENCIAL' THEN subtotal_cartas_centavos - desconto_centavos ELSE 0 END), 0) AS bruto_presencial,
                COALESCE(SUM(taxa_myp_centavos), 0) AS total_taxas,
                COALESCE(SUM(frete_recebido_centavos - frete_custo_real_centavos - custo_embalagem_centavos), 0) AS saldo_fretes,
                COALESCE(SUM(liquido_centavos), 0) AS liquido_vendas,
                COALESCE(SUM(CASE WHEN status_pagamento = 'PENDENTE' THEN liquido_centavos ELSE 0 END), 0) AS a_receber,
                COALESCE(SUM(CASE WHEN status_pagamento = 'PENDENTE' THEN 1 ELSE 0 END), 0) AS qtd_pendentes
            FROM vendas
            WHERE data LIKE ?
            """,
            (filtro_data,),
        ).fetchone()

        total_compras = conn.execute(
            "SELECT COALESCE(SUM(valor_total_centavos), 0) FROM compras_lotes WHERE data LIKE ?",
            (filtro_data,),
        ).fetchone()[0]

        total_despesas = conn.execute(
            "SELECT COALESCE(SUM(valor_centavos), 0) FROM despesas_operacionais WHERE data LIKE ?",
            (filtro_data,),
        ).fetchone()[0]

        est = conn.execute(
            f"""
            SELECT
                COALESCE(SUM(CASE WHEN e.quantidade > 0 THEN e.quantidade ELSE 0 END), 0) AS unidades,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND (e.preco_venda_centavos IS NULL OR e.preco_venda_centavos <= 0) THEN 1 ELSE 0 END), 0) AS sem_preco,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND e.preco_venda_centavos > 0 THEN e.quantidade * e.preco_venda_centavos ELSE 0 END), 0) AS valor_seu_preco,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND cat.min_preco_centavos > 0 THEN e.quantidade * cat.min_preco_centavos ELSE 0 END), 0) AS valor_min_myp
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            JOIN colecoes c ON c.id = cat.colecao_id
            {where_jogo}
            """,
            params_jogo,
        ).fetchone()

        investido_map = compras_svc.calcular_investido_por_colecao(conn)
        roi_rows = conn.execute(
            f"""
            SELECT
                c.id,
                c.nome_exibicao,
                COALESCE(NULLIF(c.jogo, ''), 'YGO') AS jogo,
                COALESCE((
                    SELECT SUM(vi.quantidade * vi.preco_unitario_centavos)
                    FROM venda_itens vi
                    JOIN estoque_itens e2 ON e2.id = vi.estoque_item_id
                    JOIN catalogo_cartas cat2 ON cat2.id = e2.catalogo_id
                    WHERE cat2.colecao_id = c.id
                ), 0) AS vendido_bruto,
                COALESCE((
                    SELECT SUM(CASE WHEN e3.quantidade > 0 THEN e3.quantidade ELSE 0 END)
                    FROM estoque_itens e3
                    JOIN catalogo_cartas cat3 ON cat3.id = e3.catalogo_id
                    WHERE cat3.colecao_id = c.id
                ), 0) AS unidades_restantes,
                COALESCE((
                    SELECT SUM(CASE WHEN e4.quantidade > 0 AND e4.preco_venda_centavos > 0 THEN e4.quantidade * e4.preco_venda_centavos ELSE 0 END)
                    FROM estoque_itens e4
                    JOIN catalogo_cartas cat4 ON cat4.id = e4.catalogo_id
                    WHERE cat4.colecao_id = c.id
                ), 0) AS valor_restante
            FROM colecoes c
            {where_jogo}
            ORDER BY c.nome_exibicao ASC
            """,
            params_jogo,
        ).fetchall()
        roi_colecoes = []
        for r in roi_rows:
            d_r = dict(r)
            d_r["investido"] = investido_map.get(d_r["id"], 0)
            roi_colecoes.append(d_r)
        roi_colecoes.sort(key=lambda x: (-x["investido"], x["nome_exibicao"]))

        fluxo_caixa = v["liquido_vendas"] - total_compras - total_despesas
        return {
            "vendas": dict(v),
            "total_compras": total_compras,
            "total_despesas": total_despesas,
            "fluxo_caixa": fluxo_caixa,
            "estoque": dict(est),
            "roi_colecoes": roi_colecoes,
        }


@router.get("/api/dashboard/insights")
def dashboard_insights(
    meses: int = Query(6, ge=3, le=12),
    dias_defasagem: int = Query(30, ge=1, le=365),
    jogo: str = Query(""),
):
    with database.get_conn() as conn:
        return obter_dashboard_insights(conn, meses=meses, dias_defasagem=dias_defasagem, jogo=jogo)


@router.get("/api/financeiro/relatorio-mensal")
def obter_relatorio_mensal(mes: str = Query("")):
    try:
        with database.get_conn() as conn:
            return relatorio_mensal.gerar_relatorio_mensal(conn, mes)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/api/financeiro/relatorio-mensal/csv")
def exportar_relatorio_mensal_csv(mes: str = Query("")):
    try:
        with database.get_conn() as conn:
            rel = relatorio_mensal.gerar_relatorio_mensal(conn, mes)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    conteudo = relatorio_mensal.gerar_csv_relatorio_mensal(rel)
    filename = f"relatorio_mei_{rel['mes']}.csv"
    return StreamingResponse(
        io.BytesIO(conteudo.encode("utf-8")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/resumo-badges")
def resumo_badges():
    with database.get_conn() as conn:
        est = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN sincronizado_myp = 0 AND (quantidade > 0 OR ja_no_myp = 1) THEN 1 ELSE 0 END), 0) AS pendentes_myp,
                COALESCE(SUM(CASE WHEN quantidade > 0 AND (preco_venda_centavos IS NULL OR preco_venda_centavos <= 0) THEN 1 ELSE 0 END), 0) AS sem_preco
            FROM estoque_itens
            """
        ).fetchone()
        vendas_pendentes = conn.execute(
            "SELECT COUNT(*) FROM vendas WHERE status_pagamento = 'PENDENTE'"
        ).fetchone()[0]
        hoje = datetime.now().strftime("%Y-%m-%d")
        res_row = conn.execute(
            """
            SELECT
                COUNT(*) AS reservas_ativas,
                COALESCE(SUM(CASE WHEN valido_ate < ? THEN 1 ELSE 0 END), 0) AS reservas_vencidas
            FROM reservas
            WHERE status = 'ATIVA'
            """,
            (hoje,),
        ).fetchone()
        bridge_pendentes = conn.execute(
            "SELECT COUNT(*) FROM bridge_inbox WHERE status = 'PENDENTE'"
        ).fetchone()[0]
        return {
            "pendentes_myp": est["pendentes_myp"],
            "sem_preco": est["sem_preco"],
            "vendas_pendentes": vendas_pendentes,
            "reservas_ativas": res_row["reservas_ativas"],
            "reservas_vencidas": res_row["reservas_vencidas"],
            "bridge_inbox_pendentes": bridge_pendentes,
        }
