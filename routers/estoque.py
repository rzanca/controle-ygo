import json
from typing import Optional

from fastapi import APIRouter, HTTPException

import database
from schemas import CasarListaIn, EstoqueUpdate, MesclarDuplicadasIn, NovaVariante, PrecificacaoLote, ReprecificacaoSeletiva
from services import agora_iso
from services.decklist_match import casar_lista_estoque
from services.precificacao import aplicar_precificacao_lote
from services.radar_precos import analisar_defasagem_precos, aplicar_reprecificacao_seletiva

router = APIRouter()


@router.post("/api/estoque")
def criar_variante(body: NovaVariante):
    agora = agora_iso()
    qtd = max(0, body.quantidade)
    pendente = 0 if qtd > 0 else 1
    entrada_em = agora if qtd > 0 else ""
    with database.get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO estoque_itens (catalogo_id, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, observacao, sincronizado_myp, atualizado_em, entrada_estoque_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                body.catalogo_id, body.idioma, body.qualidade, body.raridade, body.status,
                qtd, body.preco_venda_centavos, body.observacao, pendente, agora, entrada_em,
            ),
        )
        return {"id": cur.lastrowid}


@router.patch("/api/estoque/{item_id}")
def atualizar_estoque(item_id: int, body: EstoqueUpdate):
    with database.get_conn() as conn:
        atual = conn.execute("SELECT * FROM estoque_itens WHERE id = ?", (item_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Item não encontrado.")

        campos = []
        valores = []
        alterou_myp = False

        for attr in ("idioma", "qualidade", "raridade", "status"):
            val = getattr(body, attr)
            if val is not None and val != atual[attr]:
                campos.append(f"{attr} = ?")
                valores.append(val)
                alterou_myp = True

        if body.quantidade is not None:
            qtd = max(0, body.quantidade)
            if qtd != atual["quantidade"]:
                campos.append("quantidade = ?")
                valores.append(qtd)
                if atual["quantidade"] == 0 and qtd > 0:
                    campos.append("entrada_estoque_em = ?")
                    valores.append(agora_iso())
                if qtd > 0 or atual["ja_no_myp"] == 1:
                    alterou_myp = True

        if body.limpar_preco:
            campos.append("preco_venda_centavos = NULL")
            campos.append("precificado_auto = 0")
            alterou_myp = True
        elif body.preco_venda_centavos is not None:
            if body.preco_venda_centavos != atual["preco_venda_centavos"]:
                campos.append("preco_venda_centavos = ?")
                valores.append(body.preco_venda_centavos if body.preco_venda_centavos > 0 else None)
                campos.append("precificado_auto = 0")
                alterou_myp = True

        if body.observacao is not None and body.observacao != atual["observacao"]:
            campos.append("observacao = ?")
            valores.append(body.observacao)

        if alterou_myp:
            campos.append("sincronizado_myp = 0")

        if campos:
            campos.append("atualizado_em = ?")
            valores.append(agora_iso())
            valores.append(item_id)
            conn.execute(f"UPDATE estoque_itens SET {', '.join(campos)} WHERE id = ?", valores)

        novo = conn.execute("SELECT * FROM estoque_itens WHERE id = ?", (item_id,)).fetchone()
        return dict(novo)


@router.delete("/api/estoque/{item_id}")
def deletar_variante(item_id: int):
    with database.get_conn() as conn:
        item = conn.execute("SELECT catalogo_id FROM estoque_itens WHERE id = ?", (item_id,)).fetchone()
        if not item:
            raise HTTPException(404, "Item não encontrado.")
        total_vars = conn.execute("SELECT COUNT(*) FROM estoque_itens WHERE catalogo_id = ?", (item["catalogo_id"],)).fetchone()[0]
        if total_vars <= 1:
            raise HTTPException(400, "Mantenha ao menos uma linha base da carta; apenas zere a quantidade se não possuir estoque.")
        conn.execute("DELETE FROM estoque_itens WHERE id = ?", (item_id,))
        return {"ok": True}


@router.post("/api/estoque/mesclar-duplicadas")
def mesclar_duplicadas(body: MesclarDuplicadasIn):
    ids_unicos = list(dict.fromkeys(int(i) for i in body.itens_ids))
    if len(ids_unicos) < 2:
        raise HTTPException(400, "Selecione ao menos 2 linhas da mesma carta para mesclar.")

    agora = agora_iso()
    placeholders = ",".join("?" for _ in ids_unicos)
    with database.get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM estoque_itens WHERE id IN ({placeholders}) ORDER BY id ASC",
            ids_unicos,
        ).fetchall()
        if len(rows) != len(ids_unicos):
            raise HTTPException(404, "Um ou mais itens selecionados não foram encontrados.")

        itens = [dict(r) for r in rows]
        catalogo_ids = {int(it["catalogo_id"]) for it in itens}
        if len(catalogo_ids) != 1:
            raise HTTPException(400, "Todos os itens selecionados devem pertencer à mesma carta.")

        itens_ord = sorted(
            itens,
            key=lambda it: (0 if str(it.get("idestoque_myp") or "").strip() else 1, int(it["id"])),
        )
        sobrevivente = itens_ord[0]
        excedentes = itens_ord[1:]

        qtd_final = sum(max(0, int(it.get("quantidade") or 0)) for it in itens)

        trechos_obs: list[str] = []
        vistos_obs: set[str] = set()
        for it in itens_ord:
            bruto = str(it.get("observacao") or "").strip()
            if not bruto:
                continue
            for parte in bruto.split("|"):
                limpo = parte.strip()
                if limpo and limpo not in vistos_obs:
                    vistos_obs.add(limpo)
                    trechos_obs.append(limpo)
        obs_final = " | ".join(trechos_obs)

        preco_final = sobrevivente.get("preco_venda_centavos")
        if not preco_final or preco_final <= 0:
            precos_validos = [int(it["preco_venda_centavos"]) for it in itens if (it.get("preco_venda_centavos") or 0) > 0]
            preco_final = max(precos_validos) if precos_validos else preco_final

        if conn.in_transaction:
            conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        removidos = 0
        marcados_zerar_myp = 0
        try:
            conn.execute(
                """
                UPDATE estoque_itens
                SET quantidade = ?, observacao = ?, preco_venda_centavos = ?, sincronizado_myp = 0, atualizado_em = ?
                WHERE id = ?
                """,
                (qtd_final, obs_final, preco_final, agora, sobrevivente["id"]),
            )
            for ex in excedentes:
                tem_id_myp = bool(str(ex.get("idestoque_myp") or "").strip())
                if int(ex.get("ja_no_myp") or 0) == 1 or tem_id_myp:
                    conn.execute(
                        """
                        UPDATE estoque_itens
                        SET quantidade = 0, sincronizado_myp = 0, atualizado_em = ?
                        WHERE id = ?
                        """,
                        (agora, ex["id"]),
                    )
                    marcados_zerar_myp += 1
                else:
                    conn.execute("DELETE FROM estoque_itens WHERE id = ?", (ex["id"],))
                    removidos += 1
            conn.commit()
        except Exception:
            conn.rollback()
            raise

        return {
            "sobrevivente_id": sobrevivente["id"],
            "quantidade_final": qtd_final,
            "observacao_final": obs_final,
            "removidos": removidos,
            "marcados_zerar_myp": marcados_zerar_myp,
        }


@router.post("/api/colecoes/{colecao_id}/precificar-lote")
def precificar_lote(colecao_id: int, body: PrecificacaoLote):
    with database.get_conn() as conn:
        return aplicar_precificacao_lote(conn, colecao_id, body)


@router.get("/api/estoque/pastas")
def listar_pastas():
    with database.get_conn() as conn:
        rows = conn.execute(
            """
            SELECT DISTINCT TRIM(observacao) AS obs
            FROM estoque_itens
            WHERE observacao IS NOT NULL AND TRIM(observacao) != ''
            ORDER BY obs COLLATE NOCASE ASC
            """
        ).fetchall()
        return [r["obs"] for r in rows]


@router.get("/api/estoque/busca")
def buscar_estoque_disponivel(q: str = ""):
    termo = f"%{q.strip()}%"
    with database.get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                e.id, e.quantidade, e.preco_venda_centavos, e.idioma, e.qualidade, e.raridade, e.observacao,
                cat.codigo, cat.nome, c.nome_exibicao AS colecao, COALESCE(NULLIF(c.jogo, ''), 'YGO') AS colecao_jogo,
                COALESCE((
                    SELECT SUM(ri.quantidade)
                    FROM reserva_itens ri
                    JOIN reservas r ON r.id = ri.reserva_id
                    WHERE ri.estoque_item_id = e.id AND r.status = 'ATIVA'
                ), 0) AS qtd_reservada
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            JOIN colecoes c ON c.id = cat.colecao_id
            WHERE e.quantidade > 0
              AND (cat.nome LIKE ? OR cat.codigo LIKE ? OR e.observacao LIKE ? OR c.nome_exibicao LIKE ?)
            ORDER BY cat.nome ASC
            LIMIT 40
            """,
            (termo, termo, termo, termo),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["qtd_disponivel_visual"] = max(0, d["quantidade"] - (d.get("qtd_reservada") or 0))
            out.append(d)
        return out


@router.get("/api/estoque/global")
def listar_estoque_global(jogo: str = ""):
    jogo_norm = database.normalizar_jogo(jogo)
    where_extra = " AND c.jogo = ?" if jogo_norm else ""
    params = (jogo_norm,) if jogo_norm else ()
    with database.get_conn() as conn:
        rows = conn.execute(
            f"""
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
                c.id AS colecao_id,
                c.nome_exibicao AS colecao_nome,
                COALESCE(NULLIF(c.jogo, ''), 'YGO') AS colecao_jogo,
                COALESCE((
                    SELECT SUM(ri.quantidade)
                    FROM reserva_itens ri
                    JOIN reservas r ON r.id = ri.reserva_id
                    WHERE ri.estoque_item_id = e.id AND r.status = 'ATIVA'
                ), 0) AS qtd_reservada
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            JOIN colecoes c ON c.id = cat.colecao_id
            WHERE (e.quantidade > 0 OR (e.sincronizado_myp = 0 AND e.ja_no_myp = 1)) {where_extra}
            ORDER BY c.nome_exibicao ASC, cat.codigo ASC, e.id ASC
            """,
            params,
        ).fetchall()

        itens_out = []
        total_unidades = 0
        for r in rows:
            d = dict(r)
            d["raridades_possiveis"] = json.loads(d.pop("raridades_possiveis_json", "[]") or "[]")
            d["qtd_disponivel_visual"] = max(0, d["quantidade"] - (d.get("qtd_reservada") or 0))
            if d["quantidade"] > 0:
                total_unidades += d["quantidade"]
            itens_out.append(d)

        opcoes_globais: dict[str, list[str]] = {"idiomas": [], "qualidades": [], "status": [], "raridades": []}
        vistos: dict[str, set[str]] = {k: set() for k in opcoes_globais}
        cols = conn.execute(
            f"SELECT opcoes_json FROM colecoes c WHERE 1=1 {where_extra}",
            params,
        ).fetchall()
        for c_row in cols:
            op_dict = json.loads(c_row["opcoes_json"] or "{}")
            for chave in opcoes_globais:
                for val in op_dict.get(chave, []):
                    limpo = str(val or "").strip()
                    key = limpo.lower()
                    if limpo and key not in vistos[chave]:
                        vistos[chave].add(key)
                        opcoes_globais[chave].append(limpo)

        return {
            "itens": itens_out,
            "opcoes_globais": opcoes_globais,
            "total_unidades": total_unidades,
        }


@router.get("/api/estoque/radar-precos")
def obter_radar_precos(
    abaixo_pct: float = 10.0,
    acima_pct: float = 30.0,
    colecao_id: Optional[int] = None,
    jogo: str = "",
):
    with database.get_conn() as conn:
        return analisar_defasagem_precos(conn, abaixo_pct, acima_pct, colecao_id, jogo=jogo)


@router.post("/api/estoque/reprecificar-selecionados")
def reprecificar_selecionados(body: ReprecificacaoSeletiva):
    with database.get_conn() as conn:
        return aplicar_reprecificacao_seletiva(
            conn,
            body.itens_ids,
            body.base,
            body.percentual,
            body.piso_centavos,
            body.arredondamento_centavos,
        )


@router.post("/api/estoque/casar-lista")
def casar_lista(body: CasarListaIn):
    with database.get_conn() as conn:
        return casar_lista_estoque(conn, body.texto, body.apenas_com_preco)
