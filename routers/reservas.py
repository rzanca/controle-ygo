from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException

import database
from schemas import ReservaCreate, ReservaUpdate
from services import agora_iso
from services.picking import montar_picking_reserva

router = APIRouter()

_STATUS_VALIDOS = {"ATIVA", "CONVERTIDA", "CANCELADA"}


@router.get("/api/reservas")
def listar_reservas(status: str = "ATIVA"):
    hoje = datetime.now().strftime("%Y-%m-%d")
    with database.get_conn() as conn:
        filtro = (status or "").strip().upper()
        if filtro:
            rows = conn.execute(
                """
                SELECT r.*, c.nome AS cli_nome
                FROM reservas r
                LEFT JOIN clientes c ON c.id = r.cliente_id
                WHERE r.status = ?
                ORDER BY r.valido_ate ASC, r.id DESC
                """,
                (filtro,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT r.*, c.nome AS cli_nome
                FROM reservas r
                LEFT JOIN clientes c ON c.id = r.cliente_id
                ORDER BY CASE WHEN r.status = 'ATIVA' THEN 0 ELSE 1 END ASC, r.valido_ate ASC, r.id DESC
                """
            ).fetchall()

        if not rows:
            return []

        ids = [r["id"] for r in rows]
        placeholders = ",".join("?" for _ in ids)
        itens_rows = conn.execute(
            f"""
            SELECT ri.*, e.quantidade AS estoque_atual
            FROM reserva_itens ri
            LEFT JOIN estoque_itens e ON e.id = ri.estoque_item_id
            WHERE ri.reserva_id IN ({placeholders})
            ORDER BY ri.id ASC
            """,
            ids,
        ).fetchall()

        itens_por_res: dict[int, list[dict]] = {rid: [] for rid in ids}
        for ir in itens_rows:
            itens_por_res[ir["reserva_id"]].append(dict(ir))

        saida = []
        for r in rows:
            d = dict(r)
            cli_nome = d.pop("cli_nome", None)
            d["cliente_nome"] = cli_nome or d.get("comprador") or "Avulso"
            itens = itens_por_res.get(d["id"], [])
            d["itens"] = itens
            d["qtd_cartas"] = sum(it["quantidade"] for it in itens)
            d["total_centavos"] = sum(it["quantidade"] * it["preco_unitario_centavos"] for it in itens)
            d["vencida"] = bool(d["status"] == "ATIVA" and d["valido_ate"] < hoje)
            saida.append(d)
        return saida


@router.post("/api/reservas")
def criar_reserva(body: ReservaCreate):
    if not body.itens:
        raise HTTPException(400, "Adicione ao menos uma carta na reserva.")

    valido_ate = (body.valido_ate or "").strip()
    if not valido_ate:
        raise HTTPException(400, "Informe a data de validade da reserva.")

    agora = agora_iso()
    with database.get_conn() as conn:
        cliente_id = body.cliente_id
        comprador_nome = body.comprador.strip()

        if cliente_id:
            cli = conn.execute("SELECT id, nome FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
            if not cli:
                raise HTTPException(404, "Cliente selecionado não encontrado.")
            comprador_nome = cli["nome"]

        snapshots = []
        for it in body.itens:
            if it.quantidade <= 0:
                raise HTTPException(400, "Quantidade da reserva deve ser maior que zero.")
            est = conn.execute(
                """
                SELECT e.id, e.quantidade, e.idioma, e.qualidade, e.raridade, cat.codigo, cat.nome
                FROM estoque_itens e
                JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
                WHERE e.id = ?
                """,
                (it.estoque_item_id,),
            ).fetchone()
            if not est:
                raise HTTPException(404, f"Item de estoque {it.estoque_item_id} não encontrado.")
            if est["quantidade"] < it.quantidade:
                raise HTTPException(
                    400,
                    f"Estoque insuficiente para {est['codigo']} ({est['nome']}). Disponível: {est['quantidade']}.",
                )
            variante = " / ".join(filter(None, [est["idioma"], est["qualidade"], est["raridade"]]))
            snapshots.append((est, it, variante))

        cur = conn.execute(
            """
            INSERT INTO reservas (criado_em, valido_ate, cliente_id, comprador, status, observacao)
            VALUES (?, ?, ?, ?, 'ATIVA', ?)
            """,
            (agora, valido_ate, cliente_id, comprador_nome, body.observacao.strip()),
        )
        reserva_id = cur.lastrowid

        for est, it, variante in snapshots:
            conn.execute(
                """
                INSERT INTO reserva_itens (
                    reserva_id, estoque_item_id, codigo_snapshot, nome_snapshot,
                    variante_snapshot, quantidade, preco_unitario_centavos
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reserva_id,
                    est["id"],
                    est["codigo"],
                    est["nome"],
                    variante,
                    it.quantidade,
                    it.preco_unitario_centavos,
                ),
            )

        return {"id": reserva_id, "status": "ATIVA", "valido_ate": valido_ate}


@router.patch("/api/reservas/{reserva_id}")
def atualizar_reserva(reserva_id: int, body: ReservaUpdate):
    with database.get_conn() as conn:
        atual = conn.execute("SELECT * FROM reservas WHERE id = ?", (reserva_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Reserva não encontrada.")

        if body.itens is not None:
            if (atual["status"] or "") != "ATIVA":
                raise HTTPException(400, "Somente reservas ativas podem ter seus itens editados.")
            if not body.itens:
                raise HTTPException(400, "A reserva precisa ter ao menos 1 item.")

        campos = []
        valores = []
        if body.status is not None:
            st = body.status.strip().upper()
            if st not in _STATUS_VALIDOS:
                raise HTTPException(400, f"Status inválido: {body.status}")
            campos.append("status = ?")
            valores.append(st)

        if body.estender_dias is not None and body.estender_dias > 0:
            hoje = date.today()
            try:
                base_dt = date.fromisoformat((atual["valido_ate"] or "")[:10])
            except ValueError:
                base_dt = hoje
            nova_dt = max(base_dt, hoje) + timedelta(days=int(body.estender_dias))
            campos.append("valido_ate = ?")
            valores.append(nova_dt.isoformat())
        elif body.valido_ate is not None:
            campos.append("valido_ate = ?")
            valores.append(body.valido_ate.strip())

        if body.observacao is not None:
            campos.append("observacao = ?")
            valores.append(body.observacao.strip())
        if "cliente_id" in body.model_fields_set:
            campos.append("cliente_id = ?")
            valores.append(body.cliente_id)
        if body.comprador is not None:
            campos.append("comprador = ?")
            valores.append(body.comprador.strip())

        itens_preparados = []
        if body.itens is not None:
            for it in body.itens:
                if it.quantidade <= 0:
                    raise HTTPException(400, "Quantidade do item deve ser maior que zero.")
                est = conn.execute(
                    """
                    SELECT e.id, e.idioma, e.qualidade, e.raridade, cat.codigo, cat.nome
                    FROM estoque_itens e
                    JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
                    WHERE e.id = ?
                    """,
                    (it.estoque_item_id,),
                ).fetchone()
                if not est:
                    raise HTTPException(404, f"Item de estoque #{it.estoque_item_id} não encontrado.")
                variante = " / ".join(p for p in (est["idioma"], est["qualidade"], est["raridade"]) if p)
                itens_preparados.append((
                    reserva_id,
                    est["id"],
                    est["codigo"],
                    est["nome"],
                    variante,
                    it.quantidade,
                    it.preco_unitario_centavos,
                ))

        if conn.in_transaction:
            conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        try:
            if campos:
                valores.append(reserva_id)
                conn.execute(f"UPDATE reservas SET {', '.join(campos)} WHERE id = ?", valores)
            if body.itens is not None:
                conn.execute("DELETE FROM reserva_itens WHERE reserva_id = ?", (reserva_id,))
                for tup in itens_preparados:
                    conn.execute(
                        """
                        INSERT INTO reserva_itens (
                            reserva_id, estoque_item_id, codigo_snapshot, nome_snapshot,
                            variante_snapshot, quantidade, preco_unitario_centavos
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        tup,
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise

        novo = conn.execute("SELECT * FROM reservas WHERE id = ?", (reserva_id,)).fetchone()
        return dict(novo)


@router.delete("/api/reservas/{reserva_id}")
def excluir_reserva(reserva_id: int):
    with database.get_conn() as conn:
        atual = conn.execute("SELECT id FROM reservas WHERE id = ?", (reserva_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Reserva não encontrada.")
        conn.execute("DELETE FROM reservas WHERE id = ?", (reserva_id,))
        return {"ok": True}


@router.get("/api/reservas/{reserva_id}/picking")
def obter_picking_reserva(reserva_id: int):
    with database.get_conn() as conn:
        res = montar_picking_reserva(conn, reserva_id)
        if not res:
            raise HTTPException(404, "Reserva não encontrada.")
        return res
