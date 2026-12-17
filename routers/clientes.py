from fastapi import APIRouter, HTTPException

import database
from schemas import ClienteIn
from services import agora_iso

router = APIRouter()


@router.get("/api/clientes")
def listar_clientes(q: str = ""):
    termo = f"%{q.strip()}%"
    with database.get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                c.*,
                COUNT(v.id) AS qtd_compras,
                COALESCE(SUM(v.subtotal_cartas_centavos - v.desconto_centavos), 0) AS total_comprado_centavos,
                COALESCE(SUM(CASE WHEN v.status_pagamento = 'PENDENTE' THEN v.liquido_centavos ELSE 0 END), 0) AS total_pendente_centavos,
                MAX(v.data) AS ultima_compra
            FROM clientes c
            LEFT JOIN vendas v ON v.cliente_id = c.id
            WHERE (? = '%%')
               OR c.nome LIKE ?
               OR c.apelido_myp LIKE ?
               OR c.whatsapp LIKE ?
               OR c.cidade LIKE ?
               OR c.observacao LIKE ?
            GROUP BY c.id
            ORDER BY c.nome ASC
            """,
            (termo, termo, termo, termo, termo, termo),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/api/clientes")
def criar_cliente(body: ClienteIn):
    nome = body.nome.strip()
    if not nome:
        raise HTTPException(400, "Informe o nome do cliente.")
    with database.get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO clientes (
                nome, apelido_myp, whatsapp, cidade, observacao, criado_em,
                cpf, email, cep, logradouro, numero, complemento, bairro, uf
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                nome,
                body.apelido_myp.strip(),
                body.whatsapp.strip(),
                body.cidade.strip(),
                body.observacao.strip(),
                agora_iso(),
                body.cpf.strip(),
                body.email.strip(),
                body.cep.strip(),
                body.logradouro.strip(),
                body.numero.strip(),
                body.complemento.strip(),
                body.bairro.strip(),
                body.uf.strip().upper(),
            ),
        )
        novo = conn.execute("SELECT * FROM clientes WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(novo)


@router.patch("/api/clientes/{cliente_id}")
def atualizar_cliente(cliente_id: int, body: ClienteIn):
    nome = body.nome.strip()
    if not nome:
        raise HTTPException(400, "Informe o nome do cliente.")
    with database.get_conn() as conn:
        existe = conn.execute("SELECT id FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        if not existe:
            raise HTTPException(404, "Cliente não encontrado.")
        conn.execute(
            """
            UPDATE clientes
            SET nome = ?, apelido_myp = ?, whatsapp = ?, cidade = ?, observacao = ?,
                cpf = ?, email = ?, cep = ?, logradouro = ?, numero = ?, complemento = ?, bairro = ?, uf = ?
            WHERE id = ?
            """,
            (
                nome,
                body.apelido_myp.strip(),
                body.whatsapp.strip(),
                body.cidade.strip(),
                body.observacao.strip(),
                body.cpf.strip(),
                body.email.strip(),
                body.cep.strip(),
                body.logradouro.strip(),
                body.numero.strip(),
                body.complemento.strip(),
                body.bairro.strip(),
                body.uf.strip().upper(),
                cliente_id,
            ),
        )
        conn.execute("UPDATE vendas SET comprador = ? WHERE cliente_id = ?", (nome, cliente_id))
        atualizado = conn.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        return dict(atualizado)


@router.delete("/api/clientes/{cliente_id}")
def excluir_cliente(cliente_id: int):
    with database.get_conn() as conn:
        conn.execute("DELETE FROM clientes WHERE id = ?", (cliente_id,))
    return {"ok": True}
