import csv
import io
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

import database
from schemas import PedidoMypImportIn, VendaCreate, VendaUpdate
from services import agora_iso
from services.pedido_myp import resolver_pedido_myp
from services.picking import montar_picking_venda

router = APIRouter()


def consultar_vendas_filtradas(
    conn,
    q: str = "",
    canal: str = "",
    status_pagamento: str = "",
    cliente_id: str = "",
    data_ini: str = "",
    data_fim: str = "",
) -> tuple[list[dict], dict]:
    condicoes = ["1=1"]
    params: list = []

    if canal:
        condicoes.append("v.canal = ?")
        params.append(canal)
    if status_pagamento:
        condicoes.append("v.status_pagamento = ?")
        params.append(status_pagamento)
    if cliente_id.strip().isdigit():
        condicoes.append("v.cliente_id = ?")
        params.append(int(cliente_id))
    if data_ini:
        condicoes.append("v.data >= ?")
        params.append(data_ini)
    if data_fim:
        condicoes.append("v.data <= ?")
        params.append(data_fim)
    if q.strip():
        termo = f"%{q.strip()}%"
        condicoes.append(
            """(
                CAST(v.id AS TEXT) LIKE ?
                OR COALESCE(c.nome, v.comprador, '') LIKE ?
                OR COALESCE(c.apelido_myp, '') LIKE ?
                OR COALESCE(c.whatsapp, '') LIKE ?
                OR COALESCE(v.observacao, '') LIKE ?
                OR EXISTS (
                    SELECT 1 FROM venda_itens vi
                    WHERE vi.venda_id = v.id
                      AND (vi.codigo_snapshot LIKE ? OR vi.nome_snapshot LIKE ?)
                )
            )"""
        )
        params.extend([termo, termo, termo, termo, termo, termo, termo])

    sql = f"""
        SELECT
            v.*,
            COALESCE(c.nome, v.comprador, '') AS cliente_nome,
            COALESCE(c.apelido_myp, '') AS cliente_apelido,
            COALESCE(c.whatsapp, '') AS cliente_whatsapp,
            COALESCE(c.cidade, '') AS cliente_cidade
        FROM vendas v
        LEFT JOIN clientes c ON c.id = v.cliente_id
        WHERE {' AND '.join(condicoes)}
        ORDER BY v.data DESC, v.id DESC
        LIMIT 300
    """
    vendas_rows = conn.execute(sql, params).fetchall()
    res = []
    resumo = {
        "qtd_vendas": 0,
        "qtd_cartas": 0,
        "bruto_total": 0,
        "liquido_total": 0,
        "pendente_total": 0,
    }

    for v in vendas_rows:
        vd = dict(v)
        itens = conn.execute("SELECT * FROM venda_itens WHERE venda_id = ? ORDER BY id ASC", (v["id"],)).fetchall()
        vd["itens"] = [dict(i) for i in itens]
        qtd_cartas = sum(i["quantidade"] for i in vd["itens"])
        vd["qtd_cartas"] = qtd_cartas
        bruto_venda = (vd["subtotal_cartas_centavos"] or 0) - (vd["desconto_centavos"] or 0)
        vd["bruto_final_centavos"] = bruto_venda

        resumo["qtd_vendas"] += 1
        resumo["qtd_cartas"] += qtd_cartas
        resumo["bruto_total"] += bruto_venda
        resumo["liquido_total"] += vd["liquido_centavos"] or 0
        if vd.get("status_pagamento") == "PENDENTE":
            resumo["pendente_total"] += vd["liquido_centavos"] or 0
        res.append(vd)

    return res, resumo


@router.get("/api/vendas")
def listar_vendas(
    q: str = "",
    canal: str = "",
    status_pagamento: str = "",
    cliente_id: str = "",
    data_ini: str = "",
    data_fim: str = "",
):
    with database.get_conn() as conn:
        vendas, resumo = consultar_vendas_filtradas(conn, q, canal, status_pagamento, cliente_id, data_ini, data_fim)
        return {"vendas": vendas, "resumo": resumo}


@router.get("/api/vendas/exportar-csv")
def exportar_vendas_csv(
    q: str = "",
    canal: str = "",
    status_pagamento: str = "",
    cliente_id: str = "",
    data_ini: str = "",
    data_fim: str = "",
):
    with database.get_conn() as conn:
        vendas, _ = consultar_vendas_filtradas(conn, q, canal, status_pagamento, cliente_id, data_ini, data_fim)

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    writer.writerow([
        "id_venda", "data", "canal", "cliente", "forma_pagamento", "status_pagamento",
        "qtd_cartas", "subtotal", "desconto", "bruto_final", "taxa_myp",
        "frete_recebido", "frete_pago", "embalagem", "liquido", "observacao", "itens"
    ])
    for v in vendas:
        itens_txt = " | ".join(
            f"{i['quantidade']}x {i['codigo_snapshot']} {i['nome_snapshot']} ({database.format_csv_preco(i['preco_unitario_centavos'])})"
            for i in v["itens"]
        )
        writer.writerow([
            v["id"], v["data"], v["canal"], v["cliente_nome"], v["forma_pagamento"], v["status_pagamento"],
            v["qtd_cartas"],
            database.format_csv_preco(v["subtotal_cartas_centavos"]),
            database.format_csv_preco(v["desconto_centavos"]) or "0,00",
            database.format_csv_preco(v["bruto_final_centavos"]),
            database.format_csv_preco(v["taxa_myp_centavos"]) or "0,00",
            database.format_csv_preco(v["frete_recebido_centavos"]) or "0,00",
            database.format_csv_preco(v["frete_custo_real_centavos"]) or "0,00",
            database.format_csv_preco(v["custo_embalagem_centavos"]) or "0,00",
            database.format_csv_preco(v["liquido_centavos"]) or "0,00",
            v["observacao"] or "",
            itens_txt,
        ])

    stamp = datetime.now().strftime("%Y-%m-%d")
    return StreamingResponse(
        iter([buf.getvalue().encode("utf-8")]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="vendas_ygo_{stamp}.csv"'},
    )


@router.post("/api/vendas/importar-pedido-myp")
def importar_pedido_myp(body: PedidoMypImportIn):
    if body.schema_id and body.schema_id != "controle_ygo_pedido_myp_v1":
        raise HTTPException(400, f"Schema de pedido não suportado: {body.schema_id}")
    with database.get_conn() as conn:
        return resolver_pedido_myp(conn, body)


@router.get("/api/vendas/{venda_id}/picking")
def obter_picking_venda(venda_id: int):
    with database.get_conn() as conn:
        res = montar_picking_venda(conn, venda_id)
        if not res:
            raise HTTPException(404, "Venda não encontrada.")
        return res


@router.post("/api/vendas")
def criar_venda(body: VendaCreate):
    if not body.itens:
        raise HTTPException(400, "Adicione ao menos uma carta na venda.")

    agora = agora_iso()
    with database.get_conn() as conn:
        cliente_id = body.cliente_id
        comprador_nome = body.comprador.strip()

        if cliente_id:
            cli = conn.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
            if not cli:
                raise HTTPException(404, "Cliente selecionado não encontrado.")
            comprador_nome = cli["nome"]
            if body.comprador_dados:
                cd = body.comprador_dados
                mapa_cd = {
                    "apelido_myp": str(cd.apelido_myp or "").strip(),
                    "cidade": str(cd.cidade or "").strip(),
                    "cpf": str(cd.cpf or "").strip(),
                    "email": str(cd.email or "").strip(),
                    "cep": str(cd.cep or "").strip(),
                    "logradouro": str(cd.logradouro or "").strip(),
                    "numero": str(cd.numero or "").strip(),
                    "complemento": str(cd.complemento or "").strip(),
                    "bairro": str(cd.bairro or "").strip(),
                    "uf": str(cd.uf or "").strip().upper(),
                }
                sets_bf = []
                vals_bf = []
                for col, val in mapa_cd.items():
                    if val and not str(cli[col] or "").strip():
                        sets_bf.append(f"{col} = ?")
                        vals_bf.append(val)
                if sets_bf:
                    vals_bf.append(cliente_id)
                    conn.execute(f"UPDATE clientes SET {', '.join(sets_bf)} WHERE id = ?", vals_bf)
        elif comprador_nome:
            cli = conn.execute("SELECT * FROM clientes WHERE LOWER(nome) = LOWER(?)", (comprador_nome,)).fetchone()
            if cli:
                cliente_id = cli["id"]
                comprador_nome = cli["nome"]
                if body.comprador_dados:
                    cd = body.comprador_dados
                    mapa_cd = {
                        "apelido_myp": str(cd.apelido_myp or "").strip(),
                        "cidade": str(cd.cidade or "").strip(),
                        "cpf": str(cd.cpf or "").strip(),
                        "email": str(cd.email or "").strip(),
                        "cep": str(cd.cep or "").strip(),
                        "logradouro": str(cd.logradouro or "").strip(),
                        "numero": str(cd.numero or "").strip(),
                        "complemento": str(cd.complemento or "").strip(),
                        "bairro": str(cd.bairro or "").strip(),
                        "uf": str(cd.uf or "").strip().upper(),
                    }
                    sets_bf = []
                    vals_bf = []
                    for col, val in mapa_cd.items():
                        if val and not str(cli[col] or "").strip():
                            sets_bf.append(f"{col} = ?")
                            vals_bf.append(val)
                    if sets_bf:
                        vals_bf.append(cliente_id)
                        conn.execute(f"UPDATE clientes SET {', '.join(sets_bf)} WHERE id = ?", vals_bf)
            elif body.salvar_cliente_novo:
                cd = body.comprador_dados
                cur_cli = conn.execute(
                    """
                    INSERT INTO clientes (
                        nome, apelido_myp, cidade, cpf, email, cep,
                        logradouro, numero, complemento, bairro, uf, criado_em
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        comprador_nome,
                        str(cd.apelido_myp or "").strip() if cd else "",
                        str(cd.cidade or "").strip() if cd else "",
                        str(cd.cpf or "").strip() if cd else "",
                        str(cd.email or "").strip() if cd else "",
                        str(cd.cep or "").strip() if cd else "",
                        str(cd.logradouro or "").strip() if cd else "",
                        str(cd.numero or "").strip() if cd else "",
                        str(cd.complemento or "").strip() if cd else "",
                        str(cd.bairro or "").strip() if cd else "",
                        str(cd.uf or "").strip().upper() if cd else "",
                        agora,
                    ),
                )
                cliente_id = cur_cli.lastrowid

        subtotal = 0
        snapshots = []
        for it in body.itens:
            if it.quantidade <= 0:
                raise HTTPException(400, "Quantidade da venda deve ser maior que zero.")
            est = conn.execute(
                """
                SELECT e.*, cat.codigo, cat.nome
                FROM estoque_itens e
                JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
                WHERE e.id = ?
                """,
                (it.estoque_item_id,),
            ).fetchone()
            if not est:
                raise HTTPException(404, f"Item de estoque {it.estoque_item_id} não encontrado.")
            if est["quantidade"] < it.quantidade:
                raise HTTPException(400, f"Estoque insuficiente para {est['codigo']} ({est['nome']}). Disponível: {est['quantidade']}.")

            subtotal += it.quantidade * it.preco_unitario_centavos
            variante = " / ".join(filter(None, [est["idioma"], est["qualidade"], est["raridade"]]))
            snapshots.append((est, it, variante))

        desconto = max(0, body.desconto_centavos)
        saldo_frete = body.frete_recebido_centavos - body.frete_custo_real_centavos - body.custo_embalagem_centavos
        liquido = subtotal - desconto - body.taxa_myp_centavos + saldo_frete

        cur = conn.execute(
            """
            INSERT INTO vendas (
                data, canal, cliente_id, comprador, subtotal_cartas_centavos, desconto_centavos,
                forma_pagamento, status_pagamento, taxa_myp_centavos,
                frete_recebido_centavos, frete_custo_real_centavos, custo_embalagem_centavos,
                liquido_centavos, observacao, codigo_rastreio, transportadora
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                body.data, body.canal, cliente_id, comprador_nome, subtotal, desconto,
                body.forma_pagamento, body.status_pagamento, body.taxa_myp_centavos,
                body.frete_recebido_centavos, body.frete_custo_real_centavos,
                body.custo_embalagem_centavos, liquido, body.observacao.strip(),
                body.codigo_rastreio.strip(), body.transportadora.strip(),
            ),
        )
        venda_id = cur.lastrowid

        for est, it, variante in snapshots:
            conn.execute(
                """
                INSERT INTO venda_itens (venda_id, estoque_item_id, codigo_snapshot, nome_snapshot, variante_snapshot, quantidade, preco_unitario_centavos)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (venda_id, est["id"], est["codigo"], est["nome"], variante, it.quantidade, it.preco_unitario_centavos),
            )
            nova_qtd = est["quantidade"] - it.quantidade
            if body.marcar_pendente_myp and (nova_qtd > 0 or est["ja_no_myp"] == 1):
                conn.execute(
                    "UPDATE estoque_itens SET quantidade = ?, sincronizado_myp = 0, atualizado_em = ? WHERE id = ?",
                    (nova_qtd, agora, est["id"]),
                )
            else:
                conn.execute(
                    "UPDATE estoque_itens SET quantidade = ?, atualizado_em = ? WHERE id = ?",
                    (nova_qtd, agora, est["id"]),
                )

        if body.reserva_id:
            conn.execute(
                "UPDATE reservas SET status = 'CONVERTIDA', venda_id = ? WHERE id = ?",
                (venda_id, body.reserva_id),
            )

    return {"id": venda_id, "liquido_centavos": liquido}


@router.patch("/api/vendas/{venda_id}")
def atualizar_venda(venda_id: int, body: VendaUpdate):
    with database.get_conn() as conn:
        atual = conn.execute("SELECT * FROM vendas WHERE id = ?", (venda_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Venda não encontrada.")

        campos = []
        valores = []
        if body.status_pagamento is not None:
            campos.append("status_pagamento = ?")
            valores.append(body.status_pagamento)
        if body.forma_pagamento is not None:
            campos.append("forma_pagamento = ?")
            valores.append(body.forma_pagamento)
        if body.observacao is not None:
            campos.append("observacao = ?")
            valores.append(body.observacao.strip())
        if body.cliente_id is not None:
            if body.cliente_id == 0:
                campos.append("cliente_id = NULL")
            else:
                cli = conn.execute("SELECT id, nome FROM clientes WHERE id = ?", (body.cliente_id,)).fetchone()
                if not cli:
                    raise HTTPException(404, "Cliente não encontrado.")
                campos.append("cliente_id = ?")
                valores.append(cli["id"])
                campos.append("comprador = ?")
                valores.append(cli["nome"])
        elif body.comprador is not None:
            campos.append("comprador = ?")
            valores.append(body.comprador.strip())

        novo_liquido = int(atual["liquido_centavos"] or 0)
        if (
            body.frete_recebido_centavos is not None
            or body.frete_custo_real_centavos is not None
            or body.custo_embalagem_centavos is not None
        ):
            f_rec = (
                max(0, int(body.frete_recebido_centavos))
                if body.frete_recebido_centavos is not None
                else int(atual["frete_recebido_centavos"] or 0)
            )
            f_real = (
                max(0, int(body.frete_custo_real_centavos))
                if body.frete_custo_real_centavos is not None
                else int(atual["frete_custo_real_centavos"] or 0)
            )
            c_emb = (
                max(0, int(body.custo_embalagem_centavos))
                if body.custo_embalagem_centavos is not None
                else int(atual["custo_embalagem_centavos"] or 0)
            )
            saldo_frete = f_rec - f_real - c_emb
            novo_liquido = (
                int(atual["subtotal_cartas_centavos"] or 0)
                - int(atual["desconto_centavos"] or 0)
                - int(atual["taxa_myp_centavos"] or 0)
                + saldo_frete
            )
            if body.frete_recebido_centavos is not None:
                campos.append("frete_recebido_centavos = ?")
                valores.append(f_rec)
            if body.frete_custo_real_centavos is not None:
                campos.append("frete_custo_real_centavos = ?")
                valores.append(f_real)
            if body.custo_embalagem_centavos is not None:
                campos.append("custo_embalagem_centavos = ?")
                valores.append(c_emb)
            campos.append("liquido_centavos = ?")
            valores.append(novo_liquido)

        if campos:
            valores.append(venda_id)
            conn.execute(f"UPDATE vendas SET {', '.join(campos)} WHERE id = ?", valores)

        return {"ok": True, "liquido_centavos": novo_liquido}


@router.delete("/api/vendas/{venda_id}")
def excluir_venda(venda_id: int):
    agora = agora_iso()
    with database.get_conn() as conn:
        venda = conn.execute("SELECT * FROM vendas WHERE id = ?", (venda_id,)).fetchone()
        if not venda:
            raise HTTPException(404, "Venda não encontrada.")
        itens = conn.execute("SELECT * FROM venda_itens WHERE venda_id = ?", (venda_id,)).fetchall()
        for it in itens:
            if it["estoque_item_id"]:
                conn.execute(
                    "UPDATE estoque_itens SET quantidade = quantidade + ?, sincronizado_myp = 0, atualizado_em = ? WHERE id = ?",
                    (it["quantidade"], agora, it["estoque_item_id"]),
                )
        conn.execute("DELETE FROM vendas WHERE id = ?", (venda_id,))
    return {"ok": True}
