import csv
import io
import json
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

import database
from schemas import ColecaoUpdate
from services import agora_iso
from services.precificacao import desempatar_precos_irmas

router = APIRouter()


@router.get("/api/colecoes")
def listar_colecoes(jogo: str = Query("")):
    jogo_norm = database.normalizar_jogo(jogo)
    where_sql = "WHERE c.jogo = ?" if jogo_norm else ""
    params = (jogo_norm,) if jogo_norm else ()
    with database.get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT
                c.id,
                c.nome_slug,
                c.nome_exibicao,
                COALESCE(NULLIF(c.jogo, ''), 'YGO') AS jogo,
                c.ultima_cotacao_em,
                COUNT(DISTINCT cat.id) AS total_catalogo,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 THEN e.quantidade ELSE 0 END), 0) AS total_unidades,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND (e.preco_venda_centavos IS NULL OR e.preco_venda_centavos <= 0) THEN 1 ELSE 0 END), 0) AS sem_preco,
                COALESCE(SUM(CASE WHEN e.sincronizado_myp = 0 AND (e.quantidade > 0 OR e.ja_no_myp = 1) THEN 1 ELSE 0 END), 0) AS pendentes_sync,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND e.preco_venda_centavos > 0 THEN e.quantidade * e.preco_venda_centavos ELSE 0 END), 0) AS valor_estoque_centavos
            FROM colecoes c
            LEFT JOIN catalogo_cartas cat ON cat.colecao_id = c.id
            LEFT JOIN estoque_itens e ON e.catalogo_id = cat.id
            {where_sql}
            GROUP BY c.id
            ORDER BY c.nome_exibicao ASC
            """,
            params,
        ).fetchall()
        return [dict(r) for r in rows]


@router.patch("/api/colecoes/{colecao_id}")
def atualizar_colecao(colecao_id: int, body: ColecaoUpdate):
    with database.get_conn() as conn:
        atual = conn.execute("SELECT * FROM colecoes WHERE id = ?", (colecao_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Coleção não encontrada.")
        campos = []
        params = []
        if body.jogo is not None:
            campos.append("jogo = ?")
            params.append(body.jogo)
        if body.nome_exibicao is not None and body.nome_exibicao.strip():
            campos.append("nome_exibicao = ?")
            params.append(body.nome_exibicao.strip())
        if campos:
            params.append(colecao_id)
            conn.execute(f"UPDATE colecoes SET {', '.join(campos)} WHERE id = ?", params)
        nova = conn.execute("SELECT * FROM colecoes WHERE id = ?", (colecao_id,)).fetchone()
        return dict(nova)


@router.get("/api/colecoes/{colecao_id}/itens")
def listar_itens_colecao(colecao_id: int):
    with database.get_conn() as conn:
        col = conn.execute("SELECT * FROM colecoes WHERE id = ?", (colecao_id,)).fetchone()
        if not col:
            raise HTTPException(404, "Coleção não encontrada.")
        itens = conn.execute(
            """
            SELECT
                e.id,
                e.catalogo_id,
                e.idestoque_myp,
                e.idioma,
                e.qualidade,
                e.raridade,
                e.status,
                e.quantidade,
                e.preco_venda_centavos,
                e.observacao,
                e.precificado_auto,
                e.ja_no_myp,
                e.sincronizado_myp,
                cat.idproduto,
                cat.codigo,
                cat.nome,
                cat.qtd_mercado,
                cat.min_preco_centavos,
                cat.med_preco_centavos,
                cat.raridades_possiveis_json,
                COALESCE((
                    SELECT SUM(ri.quantidade)
                    FROM reserva_itens ri
                    JOIN reservas r ON r.id = ri.reserva_id
                    WHERE ri.estoque_item_id = e.id AND r.status = 'ATIVA'
                ), 0) AS qtd_reservada
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            WHERE cat.colecao_id = ?
            ORDER BY cat.codigo ASC, e.id ASC
            """,
            (colecao_id,),
        ).fetchall()
        col_dict = dict(col)
        col_dict["opcoes"] = json.loads(col_dict.get("opcoes_json") or "{}")
        itens_out = []
        for r in itens:
            d = dict(r)
            d["raridades_possiveis"] = json.loads(d.pop("raridades_possiveis_json", "[]") or "[]")
            d["qtd_disponivel_visual"] = max(0, d["quantidade"] - (d.get("qtd_reservada") or 0))
            itens_out.append(d)
        return {"colecao": col_dict, "itens": itens_out}


@router.get("/api/colecoes/{colecao_id}/exportar-myp")
def exportar_myp(colecao_id: int, modo: str = Query("pendentes")):
    with database.get_conn() as conn:
        col = conn.execute("SELECT nome_slug FROM colecoes WHERE id = ?", (colecao_id,)).fetchone()
        if not col:
            raise HTTPException(404, "Coleção não encontrada.")

        if modo == "todos":
            where = "cat.colecao_id = ? AND ((e.quantidade > 0 AND e.preco_venda_centavos > 0) OR (e.quantidade = 0 AND e.ja_no_myp = 1 AND e.sincronizado_myp = 0))"
        else:
            where = "cat.colecao_id = ? AND e.sincronizado_myp = 0 AND ((e.quantidade > 0 AND e.preco_venda_centavos > 0) OR (e.quantidade = 0 AND e.ja_no_myp = 1))"

        rows = conn.execute(
            f"""
            SELECT e.*, cat.idproduto, cat.codigo, cat.nome
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            WHERE {where}
            ORDER BY cat.codigo ASC, e.id ASC
            """,
            (colecao_id,),
        ).fetchall()

        if not rows:
            raise HTTPException(400, "Nenhum item pronto para exportação neste modo (verifique se há cartas sem preço definido).")

        ativas = conn.execute(
            """
            SELECT e.id, e.catalogo_id, e.idestoque_myp, e.ja_no_myp,
                   e.idioma, e.qualidade, e.raridade, e.status, e.preco_venda_centavos
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            WHERE cat.colecao_id = ?
              AND e.quantidade > 0
              AND e.preco_venda_centavos IS NOT NULL
              AND e.preco_venda_centavos > 0
            """,
            (colecao_id,),
        ).fetchall()

        ids_no_myp_por_cat: dict[int, set[int]] = {}
        grupos_colisao: dict[tuple[int, str, str, str, str, int], list[int]] = {}
        for a in ativas:
            cid = int(a["catalogo_id"])
            if int(a["ja_no_myp"] or 0) == 1 or bool((a["idestoque_myp"] or "").strip()):
                ids_no_myp_por_cat.setdefault(cid, set()).add(int(a["id"]))
            chave_col = (
                cid,
                (a["idioma"] or "").strip().lower(),
                (a["qualidade"] or "").strip().lower(),
                (a["raridade"] or "").strip().lower(),
                (a["status"] or "").strip().lower(),
                int(a["preco_venda_centavos"]),
            )
            grupos_colisao.setdefault(chave_col, []).append(int(a["id"]))

        colisoes_exemplos: list[str] = []
        total_colisoes = 0
        for r in rows:
            if int(r["quantidade"] or 0) <= 0 or not r["preco_venda_centavos"]:
                continue
            chave_r = (
                int(r["catalogo_id"]),
                (r["idioma"] or "").strip().lower(),
                (r["qualidade"] or "").strip().lower(),
                (r["raridade"] or "").strip().lower(),
                (r["status"] or "").strip().lower(),
                int(r["preco_venda_centavos"]),
            )
            if len(grupos_colisao.get(chave_r, [])) >= 2:
                total_colisoes += 1
                if len(colisoes_exemplos) < 5:
                    colisoes_exemplos.append(f"{r['codigo']} a R$ {database.format_csv_preco(r['preco_venda_centavos'])}")

        if total_colisoes > 0:
            raise HTTPException(
                400,
                f"{total_colisoes} item(ns) colidem com outra linha irmã de mesma variante e mesmo preço "
                f"(ex: {', '.join(colisoes_exemplos)}). Mescle as duplicadas ou clique em 'Desempatar +R$ 0,01' antes de exportar.",
            )

        buf = io.StringIO()
        buf.write("\ufeff")
        writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
        writer.writerow(["item_id_local", "idestoque", "idproduto", "codigo", "nome", "idioma", "qualidade", "raridade", "status", "quantidade", "preco", "acao"])
        sem_id_vistos_por_cat: set[int] = set()
        for r in rows:
            if r["quantidade"] == 0:
                acao = "ZERAR"
            else:
                cid = int(r["catalogo_id"])
                sem_id_myp = not (r["idestoque_myp"] or "").strip() and int(r["ja_no_myp"] or 0) == 0
                outra_no_myp = any(oid != int(r["id"]) for oid in ids_no_myp_por_cat.get(cid, set()))
                ja_viu_sem_id = cid in sem_id_vistos_por_cat
                if sem_id_myp and (outra_no_myp or ja_viu_sem_id):
                    acao = "CRIAR"
                else:
                    acao = "ATUALIZAR"
                if sem_id_myp:
                    sem_id_vistos_por_cat.add(cid)
            writer.writerow([
                r["id"],
                r["idestoque_myp"] or "",
                r["idproduto"],
                r["codigo"],
                r["nome"],
                r["idioma"],
                r["qualidade"],
                r["raridade"],
                r["status"],
                r["quantidade"],
                "" if acao == "ZERAR" else database.format_csv_preco(r["preco_venda_centavos"]),
                acao,
            ])

        data_str = datetime.now().strftime("%Y-%m-%d")
        filename = f"upload_myp_{col['nome_slug']}_{modo}_{data_str}.csv"
        return StreamingResponse(
            iter([buf.getvalue().encode("utf-8")]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )


@router.post("/api/colecoes/{colecao_id}/desempatar-precos")
def desempatar_precos_colecao(colecao_id: int):
    with database.get_conn() as conn:
        col = conn.execute("SELECT id FROM colecoes WHERE id = ?", (colecao_id,)).fetchone()
        if not col:
            raise HTTPException(404, "Coleção não encontrada.")
        cat_rows = conn.execute(
            "SELECT id FROM catalogo_cartas WHERE colecao_id = ?",
            (colecao_id,),
        ).fetchall()
        catalogo_ids = {int(r["id"]) for r in cat_rows}
        desempatados = desempatar_precos_irmas(conn, catalogo_ids, agora_iso())
        return {"desempatados": desempatados}


@router.post("/api/colecoes/{colecao_id}/marcar-sincronizado")
def marcar_sincronizado(colecao_id: int):
    agora = agora_iso()
    with database.get_conn() as conn:
        conn.execute(
            """
            UPDATE estoque_itens
            SET ja_no_myp = CASE WHEN quantidade > 0 THEN 1 ELSE 0 END,
                idestoque_myp = CASE WHEN quantidade = 0 THEN '' ELSE idestoque_myp END,
                sincronizado_myp = 1,
                atualizado_em = ?
            WHERE catalogo_id IN (SELECT id FROM catalogo_cartas WHERE colecao_id = ?)
              AND sincronizado_myp = 0
              AND ((quantidade > 0 AND preco_venda_centavos > 0) OR quantidade = 0)
            """,
            (agora, colecao_id),
        )
    return {"ok": True}


@router.get("/api/sync-logs")
def listar_sync_logs():
    with database.get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.*, c.nome_exibicao AS colecao_nome
            FROM sync_logs s
            LEFT JOIN colecoes c ON c.id = s.colecao_id
            ORDER BY s.id DESC
            LIMIT 30
            """
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["detalhes"] = json.loads(d.pop("detalhes_json", "[]") or "[]")
            out.append(d)
        return out
