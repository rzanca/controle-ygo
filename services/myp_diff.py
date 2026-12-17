import database


def _mesma_variante(loc: dict, csv_it: dict) -> bool:
    return (
        loc["idproduto"] == csv_it["id_prod"]
        and loc["idioma"].strip().lower() == csv_it["idioma"].strip().lower()
        and loc["qualidade"].strip().lower() == csv_it["qualidade"].strip().lower()
        and loc["raridade"].strip().lower() == csv_it["raridade"].strip().lower()
    )


def gerar_diff_estoque_myp(conn, col_id: int, col_slug: str, registros: list[dict]) -> dict:
    """Compara o CSV de estoque cadastrado no MYP contra o estoque local em 4 níveis de match."""
    locais = conn.execute(
        """
        SELECT e.*, cat.idproduto, cat.codigo, cat.nome, cat.min_preco_centavos, cat.med_preco_centavos
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        WHERE cat.colecao_id = ?
        """,
        (col_id,),
    ).fetchall()
    locais_list = [dict(r) for r in locais]

    itens_csv = []
    for reg in registros:
        itens_csv.append(
            {
                "id_est": reg.get("idestoque", ""),
                "id_prod": reg.get("idproduto", ""),
                "cod": reg.get("codigo", ""),
                "nome": reg.get("nome", ""),
                "idioma": reg.get("idioma", ""),
                "qualidade": reg.get("qualidade", ""),
                "raridade": reg.get("raridade", ""),
                "status": reg.get("status", ""),
                "qtd_myp": database.parse_int(reg.get("quantidade_cadastrada") or reg.get("quantidade"), 0),
                "preco_myp": database.parse_centavos(reg.get("preco_cadastrado") or reg.get("preco")),
                "min_p": database.parse_centavos(reg.get("min_preco_tela") or reg.get("min_preco")),
                "med_p": database.parse_centavos(reg.get("med_preco_tela") or reg.get("med_preco")),
            }
        )

    pareamento: list[dict | None] = [None] * len(itens_csv)
    usados_ids = set()

    # Fase 1: mesmo idestoque E mesma variante
    for idx, it in enumerate(itens_csv):
        if not it["id_est"]:
            continue
        m = next(
            (x for x in locais_list if x["id"] not in usados_ids and x["idestoque_myp"] == it["id_est"] and _mesma_variante(x, it)),
            None,
        )
        if m:
            pareamento[idx] = m
            usados_ids.add(m["id"])

    # Fase 2: mesma variante exata (priorizando estoque > 0 + mesmo preço; absorve troca de idestoque)
    for idx, it in enumerate(itens_csv):
        if pareamento[idx] is not None or not it["id_prod"]:
            continue
        m = next(
            (
                x for x in locais_list
                if x["id"] not in usados_ids
                and x["quantidade"] > 0
                and _mesma_variante(x, it)
                and x["preco_venda_centavos"] == it["preco_myp"]
            ),
            None,
        )
        if not m:
            m = next((x for x in locais_list if x["id"] not in usados_ids and x["quantidade"] > 0 and _mesma_variante(x, it)), None)
        if not m:
            m = next((x for x in locais_list if x["id"] not in usados_ids and _mesma_variante(x, it)), None)
        if m:
            pareamento[idx] = m
            usados_ids.add(m["id"])

    # Fase 3: mesmo idestoque (caso a variante tenha sido editada diretamente no MYP)
    for idx, it in enumerate(itens_csv):
        if pareamento[idx] is not None or not it["id_est"]:
            continue
        m = next((x for x in locais_list if x["id"] not in usados_ids and x["idestoque_myp"] == it["id_est"]), None)
        if m:
            pareamento[idx] = m
            usados_ids.add(m["id"])

    # Fase 4: reaproveita linha base zerada do mesmo idproduto
    for idx, it in enumerate(itens_csv):
        if pareamento[idx] is not None or not it["id_prod"]:
            continue
        m = next((x for x in locais_list if x["id"] not in usados_ids and x["idproduto"] == it["id_prod"] and x["quantidade"] == 0), None)
        if m:
            pareamento[idx] = m
            usados_ids.add(m["id"])

    diffs = []
    for it, match in zip(itens_csv, pareamento):
        if not match:
            diffs.append(
                {
                    "status_diff": "NOVO_NO_MYP",
                    "acao_sugerida": "criar",
                    "estoque_item_id": None,
                    "idestoque_myp": it["id_est"],
                    "idproduto": it["id_prod"],
                    "codigo": it["cod"],
                    "nome": it["nome"],
                    "idioma": it["idioma"],
                    "qualidade": it["qualidade"],
                    "raridade": it["raridade"],
                    "status": it["status"],
                    "qtd_local": 0,
                    "preco_local": None,
                    "qtd_myp": it["qtd_myp"],
                    "preco_myp": it["preco_myp"],
                    "min_preco_centavos": it["min_p"],
                    "med_preco_centavos": it["med_p"],
                }
            )
        else:
            igual = (
                match["quantidade"] == it["qtd_myp"]
                and match["preco_venda_centavos"] == it["preco_myp"]
                and _mesma_variante(match, it)
            )
            diffs.append(
                {
                    "status_diff": "IGUAL" if igual else "DIVERGENTE",
                    "acao_sugerida": "vincular_id" if igual else "atualizar_local",
                    "estoque_item_id": match["id"],
                    "idestoque_myp": it["id_est"],
                    "idproduto": it["id_prod"],
                    "codigo": it["cod"] or match["codigo"],
                    "nome": it["nome"] or match["nome"],
                    "idioma": it["idioma"] or match["idioma"],
                    "qualidade": it["qualidade"] or match["qualidade"],
                    "raridade": it["raridade"] or match["raridade"],
                    "status": it["status"] or match["status"],
                    "qtd_local": match["quantidade"],
                    "preco_local": match["preco_venda_centavos"],
                    "qtd_myp": it["qtd_myp"],
                    "preco_myp": it["preco_myp"],
                    "min_preco_centavos": it["min_p"],
                    "med_preco_centavos": it["med_p"],
                }
            )

    for loc in locais_list:
        if loc["id"] not in usados_ids and loc["quantidade"] > 0:
            diffs.append(
                {
                    "status_diff": "SOMENTE_LOCAL",
                    "acao_sugerida": "zerar_local",
                    "estoque_item_id": loc["id"],
                    "idestoque_myp": loc["idestoque_myp"],
                    "idproduto": loc["idproduto"],
                    "codigo": loc["codigo"],
                    "nome": loc["nome"],
                    "idioma": loc["idioma"],
                    "qualidade": loc["qualidade"],
                    "raridade": loc["raridade"],
                    "status": loc["status"],
                    "qtd_local": loc["quantidade"],
                    "preco_local": loc["preco_venda_centavos"],
                    "qtd_myp": 0,
                    "preco_myp": None,
                    "min_preco_centavos": loc["min_preco_centavos"],
                    "med_preco_centavos": loc["med_preco_centavos"],
                }
            )

    return {
        "tipo": "ESTOQUE_DIFF",
        "colecao_id": col_id,
        "colecao_slug": col_slug,
        "diffs": diffs,
    }
