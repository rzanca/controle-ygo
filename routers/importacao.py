import csv
import io
import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

import database
from schemas import AplicarConciliacaoPayload, AplicarYugipediaPayload
from services import agora_iso
from services.myp_diff import gerar_diff_estoque_myp
from services.yugipedia_match import analisar_yugipedia_preview

router = APIRouter()


def _ler_csv_upload(raw_bytes: bytes) -> tuple[list[str], list[dict]]:
    texto = raw_bytes.decode("utf-8-sig", errors="replace")
    linhas = [l for l in texto.splitlines() if l.strip()]
    if not linhas:
        return [], []
    sep = ";" if ";" in linhas[0] else ","
    reader = csv.DictReader(io.StringIO("\n".join(linhas)), delimiter=sep)
    headers = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
    registros = []
    for row in reader:
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        registros.append(norm)
    return headers, registros


def _garantir_colecao(conn, slug: str, nome_exibicao: str | None = None, jogo: str = "YGO") -> int:
    jogo_norm = database.normalizar_jogo(jogo) or "YGO"
    row = conn.execute("SELECT id, jogo FROM colecoes WHERE nome_slug = ?", (slug,)).fetchone()
    if row:
        if jogo_norm == "PKM" and (row["jogo"] or "YGO") != "PKM":
            conn.execute("UPDATE colecoes SET jogo = 'PKM' WHERE id = ?", (row["id"],))
        return row["id"]
    exib = (nome_exibicao or slug.replace("_", " ")).strip()
    cur = conn.execute(
        "INSERT INTO colecoes (nome_slug, nome_exibicao, jogo, ultima_cotacao_em) VALUES (?, ?, ?, ?)",
        (slug, exib, jogo_norm, agora_iso()),
    )
    return cur.lastrowid


def aplicar_resultado_sync_item(conn, reg: dict, col_id_forcado: int | None, agora: str) -> dict:
    resultado = (reg.get("sync_resultado") or "").strip().upper()
    item_id_str = str(reg.get("item_id_local") or "").strip()
    id_est_final = str(reg.get("idestoque_final") or reg.get("idestoque") or "").strip()
    id_prod = str(reg.get("idproduto") or "").strip()
    acao = str(reg.get("acao") or "").strip().upper()
    qtd = database.parse_int(reg.get("quantidade"), 0)

    item_row = None
    if item_id_str.isdigit():
        item_row = conn.execute(
            """
            SELECT e.*, cat.colecao_id, c.nome_slug
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            JOIN colecoes c ON c.id = cat.colecao_id
            WHERE e.id = ?
            """,
            (int(item_id_str),),
        ).fetchone()

    if not item_row and col_id_forcado and id_prod:
        item_row = conn.execute(
            """
            SELECT e.*, cat.colecao_id, c.nome_slug
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            JOIN colecoes c ON c.id = cat.colecao_id
            WHERE cat.colecao_id = ? AND cat.idproduto = ?
              AND LOWER(e.idioma) = LOWER(?) AND LOWER(e.qualidade) = LOWER(?) AND LOWER(e.raridade) = LOWER(?)
            LIMIT 1
            """,
            (col_id_forcado, id_prod, reg.get("idioma", ""), reg.get("qualidade", ""), reg.get("raridade", "")),
        ).fetchone()

    eh_sucesso = resultado in ("OK", "IGNORADA_JA_ZERADA")
    resultado_log = resultado
    detalhe_log = reg.get("detalhe", "")
    delta_ok = 0
    delta_falhas = 0
    delta_pendentes = 0
    novo_id_est_final = id_est_final

    if eh_sucesso:
        if item_row:
            eh_zero = (acao == "ZERAR") or (qtd == 0)
            novo_id_est = "" if eh_zero else (id_est_final or item_row["idestoque_myp"] or "")
            novo_id_est_final = novo_id_est
            conflito = None
            if not eh_zero and novo_id_est:
                conflito = conn.execute(
                    "SELECT id FROM estoque_itens WHERE idestoque_myp = ? AND id != ? LIMIT 1",
                    (novo_id_est, item_row["id"]),
                ).fetchone()
            if conflito:
                delta_falhas = 1
                resultado_log = "CONFLITO_ID_ESTOQUE"
                detalhe_log = f"idestoque já pertence ao item local #{conflito['id']} — não sobrescrito"
                conn.execute(
                    "UPDATE estoque_itens SET sincronizado_myp = 0, atualizado_em = ? WHERE id = ?",
                    (agora, item_row["id"]),
                )
            else:
                delta_ok = 1
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET sincronizado_myp = 1,
                        ja_no_myp = ?,
                        idestoque_myp = ?,
                        atualizado_em = ?
                    WHERE id = ?
                    """,
                    (0 if eh_zero else 1, novo_id_est, agora, item_row["id"]),
                )
        else:
            delta_ok = 1
    else:
        if resultado == "FALHA_SALVAMENTO":
            delta_falhas = 1
        else:
            delta_pendentes = 1
        if item_row:
            conn.execute(
                "UPDATE estoque_itens SET sincronizado_myp = 0, atualizado_em = ? WHERE id = ?",
                (agora, item_row["id"]),
            )

    detalhe_item = {
        "item_id_local": item_row["id"] if item_row else item_id_str,
        "codigo": reg.get("codigo", ""),
        "nome": reg.get("nome", ""),
        "variante": " / ".join(filter(None, [reg.get("idioma", ""), reg.get("qualidade", ""), reg.get("raridade", "")])),
        "quantidade": qtd,
        "preco": reg.get("preco", ""),
        "resultado": resultado_log,
        "detalhe": detalhe_log,
    }
    return {
        "ok": delta_ok > 0,
        "delta_ok": delta_ok,
        "delta_falhas": delta_falhas,
        "delta_pendentes": delta_pendentes,
        "resultado_final": resultado_log,
        "item_id_local": detalhe_item["item_id_local"],
        "idestoque_final": novo_id_est_final,
        "detalhe": detalhe_log,
        "colecao_id": item_row["colecao_id"] if item_row else None,
        "colecao_slug": item_row["nome_slug"] if item_row else None,
        "detalhe_item": detalhe_item,
    }


def _processar_sync_log(registros: list[dict], col_id_forcado: int | None, slug: str) -> dict:
    agora = agora_iso()
    total_ok = 0
    total_falhas = 0
    total_pendentes = 0
    detalhes = []
    col_id_detectada = col_id_forcado
    col_slug_detectada = slug

    with database.get_conn() as conn:
        if col_id_detectada:
            rc = conn.execute("SELECT id, nome_slug FROM colecoes WHERE id = ?", (col_id_detectada,)).fetchone()
            if rc:
                col_slug_detectada = rc["nome_slug"]

        for reg in registros:
            res_it = aplicar_resultado_sync_item(conn, reg, col_id_detectada, agora)
            if not col_id_detectada and res_it.get("colecao_id"):
                col_id_detectada = res_it["colecao_id"]
                col_slug_detectada = res_it["colecao_slug"] or col_slug_detectada
            total_ok += res_it["delta_ok"]
            total_falhas += res_it["delta_falhas"]
            total_pendentes += res_it["delta_pendentes"]
            detalhes.append(res_it["detalhe_item"])

        conn.execute(
            """
            INSERT INTO sync_logs (data_hora, colecao_id, colecao_slug, total_ok, total_falhas, total_pendentes, detalhes_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (agora, col_id_detectada, col_slug_detectada, total_ok, total_falhas, total_pendentes, json.dumps(detalhes, ensure_ascii=False)),
        )

    return {
        "tipo": "SYNC_LOG",
        "colecao_id": col_id_detectada,
        "colecao_slug": col_slug_detectada,
        "total_ok": total_ok,
        "total_falhas": total_falhas,
        "total_pendentes": total_pendentes,
        "detalhes": detalhes,
        "mensagem": f"Log processado ({col_slug_detectada}): {total_ok} sincronizada(s) como OK, {total_pendentes} mantida(s) pendente(s), {total_falhas} falha(s).",
    }


_PRIORIDADE_LOTE = {
    "CATALOGO": 1,
    "OPCOES": 2,
    "YUGIPEDIA": 3,
    "ESTOQUE": 4,
    "SYNC_LOG": 5,
    "LIVRO_OFERTAS": 6,
}


def _classificar_csv(headers: list[str]) -> str:
    hset = set(headers)
    if "sync_resultado" in hset:
        return "SYNC_LOG"
    if {"idproduto", "vendedor", "preco"}.issubset(hset) or {"idproduto", "raridade", "p1_preco"}.issubset(hset):
        return "LIVRO_OFERTAS"
    if "yugipedia_card_number" in hset or {"card number", "rarity"}.issubset(hset):
        return "YUGIPEDIA"
    if {"idiomas", "qualidades", "raridades"}.issubset(hset):
        return "OPCOES"
    if "quantidade_cadastrada" in hset or "idestoque" in hset:
        return "ESTOQUE"
    if {"idproduto", "codigo", "nome"}.issubset(hset):
        return "CATALOGO"
    return "DESCONHECIDO"


def _processar_csv_unico(
    tipo: str,
    registros: list[dict],
    filename: str,
    col_id_forcado: int | None,
    colecao_slug_manual: str = "",
    jogo_manual: str = "",
) -> dict:
    slug = (colecao_slug_manual or "").strip() or database.extrair_slug_colecao(filename or "colecao")
    jogo_detectado = database.detectar_jogo_por_registros(registros, filename, jogo_manual)

    def resolver_colecao(conn) -> tuple[int, str]:
        if col_id_forcado:
            row = conn.execute("SELECT id, nome_slug, jogo FROM colecoes WHERE id = ?", (col_id_forcado,)).fetchone()
            if not row:
                raise HTTPException(404, "Coleção destino selecionada não encontrada.")
            if jogo_detectado == "PKM" and (row["jogo"] or "YGO") != "PKM":
                conn.execute("UPDATE colecoes SET jogo = 'PKM' WHERE id = ?", (row["id"],))
            return row["id"], row["nome_slug"]
        cid = _garantir_colecao(conn, slug, jogo=jogo_detectado)
        return cid, slug

    if tipo == "SYNC_LOG":
        return _processar_sync_log(registros, col_id_forcado, slug)

    if tipo == "LIVRO_OFERTAS":
        from services.livro_ofertas import importar_livro_ofertas_registros
        with database.get_conn() as conn:
            col_id_alvo = col_id_forcado
            if not col_id_alvo:
                row_col = conn.execute("SELECT id FROM colecoes WHERE nome_slug = ?", (slug,)).fetchone()
                if row_col:
                    col_id_alvo = int(row_col["id"])
            res = importar_livro_ofertas_registros(conn, registros, colecao_id_forcado=col_id_alvo)
            res["colecao_slug"] = slug
            return res

    if tipo == "YUGIPEDIA":
        with database.get_conn() as conn:
            if col_id_forcado:
                row_col = conn.execute("SELECT id, nome_slug, opcoes_json FROM colecoes WHERE id = ?", (col_id_forcado,)).fetchone()
            else:
                row_col = conn.execute("SELECT id, nome_slug, opcoes_json FROM colecoes WHERE nome_slug = ?", (slug,)).fetchone()

            if not row_col:
                raise HTTPException(
                    400,
                    "Selecione no dropdown 'Coleção destino' a coleção já importada do MYP antes de analisar o CSV do Yugipedia.",
                )

            return analisar_yugipedia_preview(
                conn, row_col["id"], row_col["nome_slug"], row_col["opcoes_json"] or "{}", registros
            )

    if tipo == "OPCOES":
        opcoes = {
            "idiomas": sorted({r.get("idiomas", "") for r in registros if r.get("idiomas")}),
            "qualidades": sorted({r.get("qualidades", "") for r in registros if r.get("qualidades")}),
            "raridades": sorted({r.get("raridades", "") for r in registros if r.get("raridades")}),
            "status": sorted({r.get("status", "") for r in registros if r.get("status")}),
        }
        with database.get_conn() as conn:
            col_id, col_slug = resolver_colecao(conn)
            conn.execute(
                "UPDATE colecoes SET opcoes_json = ? WHERE id = ?",
                (json.dumps(opcoes, ensure_ascii=False), col_id),
            )
        return {
            "tipo": "OPCOES",
            "colecao_id": col_id,
            "colecao_slug": col_slug,
            "mensagem": f"Opções de dropdown salvas para {col_slug}.",
            "opcoes": opcoes,
        }

    if tipo == "ESTOQUE":
        with database.get_conn() as conn:
            col_id, col_slug = resolver_colecao(conn)
            return gerar_diff_estoque_myp(conn, col_id, col_slug, registros)

    if tipo == "CATALOGO":
        novas = 0
        atualizadas = 0
        agora = agora_iso()
        with database.get_conn() as conn:
            col_id, col_slug = resolver_colecao(conn)
            conn.execute("UPDATE colecoes SET ultima_cotacao_em = ? WHERE id = ?", (agora, col_id))
            for reg in registros:
                id_prod = reg.get("idproduto", "")
                if not id_prod:
                    continue
                cod = reg.get("codigo", "")
                nome = reg.get("nome", "")
                qtd_merc = database.parse_int(reg.get("qtd_mercado"), 0)
                min_p = database.parse_centavos(reg.get("min_preco"))
                med_p = database.parse_centavos(reg.get("med_preco"))

                existente = conn.execute(
                    "SELECT id FROM catalogo_cartas WHERE colecao_id = ? AND idproduto = ?",
                    (col_id, id_prod),
                ).fetchone()

                if existente:
                    cat_id = existente["id"]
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
                        INSERT INTO catalogo_cartas (colecao_id, idproduto, codigo, nome, qtd_mercado, min_preco_centavos, med_preco_centavos, atualizado_em)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (col_id, id_prod, cod, nome, qtd_merc, min_p, med_p, agora),
                    )
                    cat_id = cur.lastrowid
                    novas += 1

                tem_est = conn.execute("SELECT id FROM estoque_itens WHERE catalogo_id = ? LIMIT 1", (cat_id,)).fetchone()
                if not tem_est:
                    conn.execute(
                        """
                        INSERT INTO estoque_itens (catalogo_id, idioma, qualidade, raridade, status, quantidade, sincronizado_myp, atualizado_em)
                        VALUES (?, ?, ?, ?, ?, 0, 1, ?)
                        """,
                        (
                            cat_id,
                            reg.get("idioma", ""),
                            reg.get("qualidade", ""),
                            reg.get("raridade", ""),
                            reg.get("status", ""),
                            agora,
                        ),
                    )

        return {
            "tipo": "CATALOGO",
            "colecao_id": col_id,
            "colecao_slug": col_slug,
            "mensagem": f"Catálogo '{col_slug}' importado: {novas} novas cartas, {atualizadas} cotações atualizadas.",
        }

    raise HTTPException(400, "Cabeçalho CSV não reconhecido como Catálogo, Opções, Estoque MYP ou Yugipedia.")


@router.post("/api/importar/csv")
async def importar_csv(
    file: UploadFile = File(...),
    colecao_slug_manual: str = Form(""),
    colecao_id_manual: str = Form(""),
    jogo_manual: str = Form(""),
):
    raw = await file.read()
    headers, registros = _ler_csv_upload(raw)
    if not headers or not registros:
        raise HTTPException(400, "CSV vazio ou formato inválido.")

    tipo = _classificar_csv(headers)
    if tipo == "DESCONHECIDO":
        raise HTTPException(400, "Cabeçalho CSV não reconhecido como Catálogo, Opções, Estoque MYP ou Yugipedia.")

    col_id_forcado = int(colecao_id_manual) if colecao_id_manual.strip().isdigit() else None
    return _processar_csv_unico(tipo, registros, file.filename or "colecao", col_id_forcado, colecao_slug_manual, jogo_manual)


@router.post("/api/importar/lote")
async def importar_lote(
    files: list[UploadFile] = File(...),
    colecao_id_manual: str = Form(""),
    colecao_slug_manual: str = Form(""),
    jogo_manual: str = Form(""),
):
    if not files:
        raise HTTPException(400, "Nenhum arquivo CSV enviado.")

    itens_lote = []
    for f in files:
        fname = f.filename or "arquivo.csv"
        raw = await f.read()
        headers, registros = _ler_csv_upload(raw)
        if not headers or not registros:
            raise HTTPException(400, f"CSV vazio ou formato inválido: '{fname}'.")
        tipo = _classificar_csv(headers)
        if tipo == "DESCONHECIDO":
            raise HTTPException(400, f"Cabeçalho CSV não reconhecido no arquivo '{fname}'.")
        itens_lote.append({"filename": fname, "tipo": tipo, "registros": registros})

    itens_lote.sort(key=lambda x: _PRIORIDADE_LOTE[x["tipo"]])

    col_id_atual = int(colecao_id_manual) if colecao_id_manual.strip().isdigit() else None
    col_slug_atual = (colecao_slug_manual or "").strip()

    etapas = []
    yugipedia_preview = None
    estoque_diff = None
    sync_logs = []

    for item in itens_lote:
        res = _processar_csv_unico(
            item["tipo"],
            item["registros"],
            item["filename"],
            col_id_atual,
            col_slug_atual,
            jogo_manual,
        )
        if not col_id_atual and res.get("colecao_id"):
            col_id_atual = res["colecao_id"]
        if not col_slug_atual and res.get("colecao_slug"):
            col_slug_atual = res["colecao_slug"]

        if item["tipo"] == "YUGIPEDIA":
            yugipedia_preview = res
            r_y = res.get("resumo", {})
            msg = f"Análise Yugipedia pronta: {r_y.get('ok', 0)} OK, {r_y.get('atencao', 0)} Atenção, {r_y.get('sem_match', 0)} Sem Match."
        elif item["tipo"] == "ESTOQUE":
            estoque_diff = res
            msg = f"Conciliação de estoque pronta: {len(res.get('diffs', []))} registro(s) comparado(s)."
        elif item["tipo"] == "SYNC_LOG":
            sync_logs.append(res)
            msg = res.get("mensagem", "Log processado.")
        else:
            msg = res.get("mensagem", "Importado.")

        etapas.append({"arquivo": item["filename"], "tipo": item["tipo"], "mensagem": msg})

    return {
        "tipo": "LOTE",
        "colecao_id": col_id_atual,
        "colecao_slug": col_slug_atual,
        "etapas": etapas,
        "yugipedia_preview": yugipedia_preview,
        "estoque_diff": estoque_diff,
        "sync_logs": sync_logs,
    }


@router.post("/api/importar/yugipedia/aplicar")
def aplicar_yugipedia(payload: AplicarYugipediaPayload):
    agora = agora_iso()
    aplicados = 0
    linhas_atualizadas = 0

    with database.get_conn() as conn:
        for it in payload.itens:
            rars_limpas = [r.strip() for r in it.raridades_possiveis if r and r.strip()]
            padrao = (it.raridade_padrao or (rars_limpas[0] if rars_limpas else "")).strip()
            if padrao and padrao not in rars_limpas:
                rars_limpas.insert(0, padrao)

            conn.execute(
                "UPDATE catalogo_cartas SET raridades_possiveis_json = ?, atualizado_em = ? WHERE id = ? AND colecao_id = ?",
                (json.dumps(rars_limpas, ensure_ascii=False), agora, it.catalogo_id, payload.colecao_id),
            )
            aplicados += 1

            if it.atualizar_linhas_estoque and padrao:
                cur = conn.execute(
                    """
                    UPDATE estoque_itens
                    SET raridade = ?, atualizado_em = ?
                    WHERE catalogo_id = ? AND ja_no_myp = 0
                    """,
                    (padrao, agora, it.catalogo_id),
                )
                linhas_atualizadas += cur.rowcount

    return {"aplicados": aplicados, "linhas_atualizadas": linhas_atualizadas}


@router.post("/api/importar/estoque/aplicar")
def aplicar_conciliacao(payload: AplicarConciliacaoPayload):
    agora = agora_iso()
    aplicados = 0
    with database.get_conn() as conn:
        for item in payload.itens:
            if item.acao == "criar":
                cat = conn.execute(
                    "SELECT id FROM catalogo_cartas WHERE colecao_id = ? AND idproduto = ?",
                    (payload.colecao_id, item.idproduto),
                ).fetchone()
                if cat:
                    cat_id = cat["id"]
                    if item.min_preco_centavos is not None or item.med_preco_centavos is not None:
                        conn.execute(
                            "UPDATE catalogo_cartas SET min_preco_centavos = COALESCE(?, min_preco_centavos), med_preco_centavos = COALESCE(?, med_preco_centavos), atualizado_em = ? WHERE id = ?",
                            (item.min_preco_centavos, item.med_preco_centavos, agora, cat_id),
                        )
                else:
                    cur = conn.execute(
                        """
                        INSERT INTO catalogo_cartas (colecao_id, idproduto, codigo, nome, min_preco_centavos, med_preco_centavos, atualizado_em)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (payload.colecao_id, item.idproduto, item.codigo, item.nome, item.min_preco_centavos, item.med_preco_centavos, agora),
                    )
                    cat_id = cur.lastrowid

                entrada_em = agora if item.quantidade > 0 else ""
                conn.execute(
                    """
                    INSERT INTO estoque_itens (catalogo_id, idestoque_myp, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, ja_no_myp, sincronizado_myp, atualizado_em, entrada_estoque_em)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 1, ?, ?)
                    """,
                    (cat_id, item.idestoque_myp, item.idioma, item.qualidade, item.raridade, item.status, item.quantidade, item.preco_centavos, agora, entrada_em),
                )
                aplicados += 1

            elif item.acao == "atualizar_local" and item.estoque_item_id:
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET idestoque_myp = ?, idioma = ?, qualidade = ?, raridade = ?, status = ?,
                        quantidade = ?, preco_venda_centavos = ?, ja_no_myp = 1, sincronizado_myp = 1, atualizado_em = ?,
                        entrada_estoque_em = CASE WHEN quantidade = 0 AND ? > 0 THEN ? ELSE entrada_estoque_em END
                    WHERE id = ?
                    """,
                    (
                        item.idestoque_myp, item.idioma, item.qualidade, item.raridade, item.status,
                        item.quantidade, item.preco_centavos, agora,
                        item.quantidade, agora, item.estoque_item_id,
                    ),
                )
                aplicados += 1

            elif item.acao == "vincular_id" and item.estoque_item_id:
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET idestoque_myp = ?, ja_no_myp = 1, sincronizado_myp = 1, atualizado_em = ?
                    WHERE id = ?
                    """,
                    (item.idestoque_myp, agora, item.estoque_item_id),
                )
                aplicados += 1

            elif item.acao == "zerar_local" and item.estoque_item_id:
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET quantidade = 0, idestoque_myp = '', ja_no_myp = 0, sincronizado_myp = 1, atualizado_em = ?
                    WHERE id = ?
                    """,
                    (agora, item.estoque_item_id),
                )
                aplicados += 1

    return {"aplicados": aplicados}
