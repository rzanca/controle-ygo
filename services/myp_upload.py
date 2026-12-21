import database


def montar_lote_upload_myp(conn, colecao_id: int, modo: str = "pendentes") -> dict:
    """
    Seleciona itens prontos para upload ao MYP, bloqueia colisões de preço
    entre linhas irmãs de mesma variante e classifica cada item como
    CRIAR, ATUALIZAR ou ZERAR.
    """
    col = conn.execute("SELECT id, nome_slug FROM colecoes WHERE id = ?", (colecao_id,)).fetchone()
    if not col:
        raise LookupError("Coleção não encontrada.")

    if modo == "todos":
        where = (
            "cat.colecao_id = ? AND "
            "((e.quantidade > 0 AND e.preco_venda_centavos > 0) "
            "OR (e.quantidade = 0 AND e.ja_no_myp = 1 AND e.sincronizado_myp = 0))"
        )
    else:
        where = (
            "cat.colecao_id = ? AND e.sincronizado_myp = 0 AND "
            "((e.quantidade > 0 AND e.preco_venda_centavos > 0) "
            "OR (e.quantidade = 0 AND e.ja_no_myp = 1))"
        )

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
        raise ValueError(
            "Nenhum item pronto para exportação neste modo (verifique se há cartas sem preço definido)."
        )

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
                colisoes_exemplos.append(
                    f"{r['codigo']} a R$ {database.format_csv_preco(r['preco_venda_centavos'])}"
                )

    if total_colisoes > 0:
        raise ValueError(
            f"{total_colisoes} item(ns) colidem com outra linha irmã de mesma variante e mesmo preço "
            f"(ex: {', '.join(colisoes_exemplos)}). Mescle as duplicadas ou clique em 'Desempatar +R$ 0,01' antes de exportar."
        )

    itens: list[dict] = []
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
        preco_cent = None if acao == "ZERAR" else r["preco_venda_centavos"]
        itens.append(
            {
                "item_id_local": int(r["id"]),
                "idestoque": r["idestoque_myp"] or "",
                "idproduto": r["idproduto"],
                "codigo": r["codigo"],
                "nome": r["nome"],
                "idioma": r["idioma"],
                "qualidade": r["qualidade"],
                "raridade": r["raridade"],
                "status": r["status"],
                "quantidade": int(r["quantidade"]),
                "preco": "" if acao == "ZERAR" else database.format_csv_preco(preco_cent),
                "preco_centavos": int(preco_cent) if preco_cent else None,
                "acao": acao,
            }
        )

    return {
        "colecao_id": int(col["id"]),
        "colecao_slug": col["nome_slug"],
        "modo": modo,
        "itens": itens,
    }
