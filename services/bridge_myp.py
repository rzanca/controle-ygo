import json

import database
from routers.importacao import aplicar_resultado_sync_item
from schemas import (
    BridgeConfirmarItemIn,
    BridgeFinalizarSyncIn,
    BridgeLivroOfertasIn,
    BridgeSyncColecaoIn,
)
from services import agora_iso, bridge as bridge_svc
from services.livro_ofertas import (
    gerar_fila_cotacao_colecao,
    importar_livro_ofertas_registros,
)
from services.myp_diff import gerar_diff_estoque_myp
from services.myp_upload import montar_lote_upload_myp


def resolver_colecao_bridge(
    conn,
    colecao_id: int | None = None,
    myp_idedicao: str = "",
    nome_slug: str = "",
):
    if colecao_id:
        row = conn.execute("SELECT * FROM colecoes WHERE id = ?", (int(colecao_id),)).fetchone()
        if row:
            return row
    ided = str(myp_idedicao or "").strip()
    if ided:
        row = conn.execute("SELECT * FROM colecoes WHERE myp_idedicao = ? LIMIT 1", (ided,)).fetchone()
        if row:
            return row
    slug = str(nome_slug or "").strip()
    if slug:
        row = conn.execute("SELECT * FROM colecoes WHERE nome_slug = ? LIMIT 1", (slug,)).fetchone()
        if row:
            return row
    return None


def _detectar_jogo_sync(body: BridgeSyncColecaoIn) -> str:
    manual = database.normalizar_jogo(body.jogo)
    if manual:
        return manual
    if str(body.myp_idmarca or "").strip() == "2" or "/pokemon/" in str(body.myp_url or "").lower():
        return "PKM"
    return database.detectar_jogo_por_registros(body.catalogo, body.nome_slug)


def _parse_preco_catalogo(reg: dict, chave_centavos: str, chave_str: str) -> int | None:
    if chave_centavos in reg and reg[chave_centavos] is not None:
        try:
            return int(reg[chave_centavos])
        except (TypeError, ValueError):
            pass
    return database.parse_centavos(reg.get(chave_str))


def sincronizar_colecao_myp_bridge(conn, body: BridgeSyncColecaoIn) -> dict:
    agora = agora_iso()
    bkp = bridge_svc.garantir_backup_se_ativo(conn, "sync_colecao")
    jogo = _detectar_jogo_sync(body)
    slug = (body.nome_slug or "").strip() or "colecao_sem_nome"
    exib = (body.nome_exibicao or slug.replace("_", " ")).strip()

    col_row = resolver_colecao_bridge(conn, body.colecao_id, body.myp_idedicao, slug)
    if col_row:
        col_id = int(col_row["id"])
        col_slug = col_row["nome_slug"]
        nome_exib = col_row["nome_exibicao"]
        if jogo == "PKM" and (col_row["jogo"] or "YGO") != "PKM":
            conn.execute("UPDATE colecoes SET jogo = 'PKM' WHERE id = ?", (col_id,))
        else:
            jogo = col_row["jogo"] or jogo
    else:
        cur = conn.execute(
            """
            INSERT INTO colecoes
                (nome_slug, nome_exibicao, jogo, ultima_cotacao_em, myp_idedicao, myp_idmarca, myp_url)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (slug, exib, jogo, agora, body.myp_idedicao.strip(), body.myp_idmarca.strip(), body.myp_url.strip()),
        )
        col_id = int(cur.lastrowid)
        col_slug = slug
        nome_exib = exib

    conn.execute(
        """
        UPDATE colecoes
        SET ultima_cotacao_em = ?,
            myp_idedicao = CASE WHEN ? != '' THEN ? ELSE COALESCE(myp_idedicao, '') END,
            myp_idmarca = CASE WHEN ? != '' THEN ? ELSE COALESCE(myp_idmarca, '') END,
            myp_url = CASE WHEN ? != '' THEN ? ELSE COALESCE(myp_url, '') END
        WHERE id = ?
        """,
        (
            agora,
            body.myp_idedicao.strip(), body.myp_idedicao.strip(),
            body.myp_idmarca.strip(), body.myp_idmarca.strip(),
            body.myp_url.strip(), body.myp_url.strip(),
            col_id,
        ),
    )

    opcoes_atualizadas = False
    if body.opcoes:
        op_limpo = {
            chave: sorted({str(v).strip() for v in (body.opcoes.get(chave) or []) if str(v).strip()})
            for chave in ("idiomas", "qualidades", "raridades", "status")
        }
        if any(op_limpo.values()):
            conn.execute(
                "UPDATE colecoes SET opcoes_json = ? WHERE id = ?",
                (json.dumps(op_limpo, ensure_ascii=False), col_id),
            )
            opcoes_atualizadas = True

    novas = 0
    atualizadas = 0
    for reg in body.catalogo:
        id_prod = str(reg.get("idproduto") or "").strip()
        if not id_prod:
            continue
        cod = str(reg.get("codigo") or "").strip()
        nome = str(reg.get("nome") or "").strip()
        qtd_merc = database.parse_int(reg.get("qtd_mercado"), 0)
        min_p = _parse_preco_catalogo(reg, "min_preco_centavos", "min_preco")
        med_p = _parse_preco_catalogo(reg, "med_preco_centavos", "med_preco")

        existente = conn.execute(
            "SELECT id FROM catalogo_cartas WHERE colecao_id = ? AND idproduto = ?",
            (col_id, id_prod),
        ).fetchone()
        if existente:
            cat_id = int(existente["id"])
            conn.execute(
                """
                UPDATE catalogo_cartas
                SET codigo = ?, nome = ?, qtd_mercado = ?, min_preco_centavos = ?, med_preco_centavos = ?, atualizado_em = ?
                WHERE id = ?
                """,
                (cod, nome, qtd_merc, min_p, med_p, agora, cat_id),
            )
            atualizadas += 1
        else:
            cur = conn.execute(
                """
                INSERT INTO catalogo_cartas
                    (colecao_id, idproduto, codigo, nome, qtd_mercado, min_preco_centavos, med_preco_centavos, atualizado_em)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (col_id, id_prod, cod, nome, qtd_merc, min_p, med_p, agora),
            )
            cat_id = int(cur.lastrowid)
            novas += 1

        tem_est = conn.execute("SELECT id FROM estoque_itens WHERE catalogo_id = ? LIMIT 1", (cat_id,)).fetchone()
        if not tem_est:
            conn.execute(
                """
                INSERT INTO estoque_itens
                    (catalogo_id, idioma, qualidade, raridade, status, quantidade, sincronizado_myp, atualizado_em)
                VALUES (?, ?, ?, ?, ?, 0, 1, ?)
                """,
                (
                    cat_id,
                    str(reg.get("idioma") or "").strip(),
                    str(reg.get("qualidade") or "").strip(),
                    str(reg.get("raridade") or "").strip(),
                    str(reg.get("status") or "").strip(),
                    agora,
                ),
            )

    diff_total = 0
    diff_divergentes = 0
    inbox_id = None
    if body.estoque_cadastrado:
        diff = gerar_diff_estoque_myp(conn, col_id, col_slug, body.estoque_cadastrado)
        diffs = diff.get("diffs") or []
        diff_total = len(diffs)
        diff_divergentes = sum(1 for d in diffs if d.get("status_diff") != "IGUAL")
        if diff_divergentes > 0:
            inbox_id = bridge_svc.criar_ou_atualizar_inbox(
                conn,
                tipo="ESTOQUE_DIFF",
                colecao_id=col_id,
                titulo=f"Conciliação MYP — {nome_exib}",
                resumo={
                    "colecao_slug": col_slug,
                    "total": diff_total,
                    "divergentes": diff_divergentes,
                },
                payload=diff,
                substituir_pendente_mesma_colecao=True,
            )

    return {
        "colecao_id": col_id,
        "colecao_slug": col_slug,
        "jogo": jogo,
        "novas_cartas": novas,
        "cotacoes_atualizadas": atualizadas,
        "opcoes_atualizadas": opcoes_atualizadas,
        "diff_total": diff_total,
        "diff_divergentes": diff_divergentes,
        "inbox_id": inbox_id,
        "backup_arquivo": bkp.get("arquivo") if bkp and bkp.get("criado") else None,
    }


def obter_pendentes_myp_bridge(
    conn,
    colecao_id: int | None = None,
    myp_idedicao: str = "",
    nome_slug: str = "",
    modo: str = "pendentes",
    criar_backup: bool = True,
) -> dict:
    col = resolver_colecao_bridge(conn, colecao_id, myp_idedicao, nome_slug)
    if not col:
        raise LookupError("Coleção não encontrada no Controle YGO.")
    lote = montar_lote_upload_myp(conn, int(col["id"]), modo=modo)
    bkp = bridge_svc.garantir_backup_se_ativo(conn, "upload_myp") if criar_backup else None
    return {
        "colecao_id": lote["colecao_id"],
        "colecao_slug": lote["colecao_slug"],
        "modo": lote["modo"],
        "backup_arquivo": bkp.get("arquivo") if bkp and bkp.get("criado") else None,
        "total": len(lote["itens"]),
        "itens": lote["itens"],
    }


def confirmar_item_myp_bridge(conn, body: BridgeConfirmarItemIn) -> dict:
    agora = agora_iso()
    reg = body.model_dump()
    res = aplicar_resultado_sync_item(conn, reg, body.colecao_id, agora)
    return {
        "ok": res["ok"],
        "resultado_final": res["resultado_final"],
        "item_id_local": res["item_id_local"],
        "idestoque_final": res["idestoque_final"],
        "detalhe": res["detalhe"],
    }


def finalizar_sync_myp_bridge(conn, body: BridgeFinalizarSyncIn) -> dict:
    agora = agora_iso()
    total_ok = 0
    total_falhas = 0
    total_pendentes = 0
    for d in body.detalhes:
        res = str(d.get("resultado") or d.get("sync_resultado") or "").strip().upper()
        if res in ("OK", "IGNORADA_JA_ZERADA"):
            total_ok += 1
        elif res in ("FALHA_SALVAMENTO", "CONFLITO_ID_ESTOQUE"):
            total_falhas += 1
        else:
            total_pendentes += 1

    col_slug = body.colecao_slug
    if body.colecao_id and not col_slug:
        row = conn.execute("SELECT nome_slug FROM colecoes WHERE id = ?", (int(body.colecao_id),)).fetchone()
        if row:
            col_slug = row["nome_slug"]

    cur = conn.execute(
        """
        INSERT INTO sync_logs
            (data_hora, colecao_id, colecao_slug, total_ok, total_falhas, total_pendentes, detalhes_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            agora,
            body.colecao_id,
            col_slug or "colecao",
            total_ok,
            total_falhas,
            total_pendentes,
            json.dumps(body.detalhes, ensure_ascii=False),
        ),
    )
    return {
        "sync_log_id": int(cur.lastrowid),
        "total_ok": total_ok,
        "total_falhas": total_falhas,
        "total_pendentes": total_pendentes,
    }


def obter_fila_cotacao_bridge(
    conn,
    colecao_id: int | None = None,
    myp_idedicao: str = "",
    nome_slug: str = "",
    modo: str = "inteligente",
    min_preco_centavos: int = 200,
) -> dict:
    col = resolver_colecao_bridge(conn, colecao_id, myp_idedicao, nome_slug)
    if not col:
        raise LookupError("Coleção não encontrada no Controle YGO.")
    return gerar_fila_cotacao_colecao(
        conn,
        int(col["id"]),
        modo=modo,
        min_preco_centavos=int(min_preco_centavos),
    )


def importar_livro_ofertas_bridge(conn, body: BridgeLivroOfertasIn) -> dict:
    col = resolver_colecao_bridge(conn, body.colecao_id, body.myp_idedicao, body.nome_slug)
    col_id_alvo = int(col["id"]) if col else body.colecao_id

    registros_planos: list[dict] = []
    for item in body.registros:
        if isinstance(item, dict) and isinstance(item.get("ofertas"), list):
            for of in item["ofertas"]:
                if not isinstance(of, dict):
                    continue
                registros_planos.append(
                    {
                        "idproduto": item.get("idproduto") or of.get("idproduto") or "",
                        "codigo": item.get("codigo") or of.get("codigo") or "",
                        "nome": item.get("nome") or of.get("nome") or "",
                        **of,
                    }
                )
        elif isinstance(item, dict):
            registros_planos.append(item)

    return importar_livro_ofertas_registros(conn, registros_planos, colecao_id_forcado=col_id_alvo)
