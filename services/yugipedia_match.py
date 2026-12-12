import json
import re

import database


def analisar_yugipedia_preview(conn, col_id: int, col_slug: str, opcoes_json: str, registros: list[dict]) -> dict:
    """Reconcilia cartas e raridades do CSV do Yugipedia com o catálogo MYP da coleção."""
    opcoes_dict = json.loads(opcoes_json or "{}")
    opcoes_raridades = opcoes_dict.get("raridades") or []

    yugi_entradas = []
    raridades_nao_mapeadas = []

    for idx, reg in enumerate(registros):
        cod_y = reg.get("yugipedia_card_number") or reg.get("card number") or ""
        nome_y = reg.get("name") or ""
        rars_raw = reg.get("rarities") or reg.get("rarity") or ""
        if not cod_y or not rars_raw:
            continue

        info_cod = database.normalizar_codigo_carta(cod_y)
        tags = database.extrair_tags_variante(nome_y)
        rars_orig = [p.strip() for p in re.split(r"[|\n]+", rars_raw) if p.strip()]
        rars_map = []
        tem_nao_mapeada = False
        for r_orig in rars_orig:
            r_m, ok = database.mapear_raridade_myp_detalhado(r_orig, opcoes_raridades)
            if not ok and r_orig not in raridades_nao_mapeadas:
                raridades_nao_mapeadas.append(r_orig)
            if not ok:
                tem_nao_mapeada = True
            if r_m and r_m not in rars_map:
                rars_map.append(r_m)

        yugi_entradas.append(
            {
                "idx": idx,
                "codigo": cod_y,
                "nome": nome_y,
                "base_sem_regiao": info_cod["base_sem_regiao"],
                "sufixo": info_cod["sufixo"],
                "tags": sorted(tags),
                "raridades_originais": rars_orig,
                "raridades_mapeadas": rars_map,
                "tem_nao_mapeada": tem_nao_mapeada,
            }
        )

    yugi_por_base: dict[str, list[dict]] = {}
    for ye in yugi_entradas:
        yugi_por_base.setdefault(ye["base_sem_regiao"], []).append(ye)

    cartas = conn.execute(
        """
        SELECT
            cat.id AS catalogo_id,
            cat.codigo,
            cat.nome,
            cat.qtd_mercado,
            (SELECT e.raridade FROM estoque_itens e WHERE e.catalogo_id = cat.id ORDER BY e.id ASC LIMIT 1) AS raridade_atual,
            (SELECT MAX(e.ja_no_myp) FROM estoque_itens e WHERE e.catalogo_id = cat.id) AS ja_no_myp,
            (SELECT COALESCE(SUM(e.quantidade), 0) FROM estoque_itens e WHERE e.catalogo_id = cat.id) AS qtd_estoque
        FROM catalogo_cartas cat
        WHERE cat.colecao_id = ?
        ORDER BY cat.codigo ASC
        """,
        (col_id,),
    ).fetchall()

    myp_por_base: dict[str, list[dict]] = {}
    for c in cartas:
        cd = dict(c)
        info_c = database.normalizar_codigo_carta(cd["codigo"])
        cd["_cod"] = info_c
        cd["_tags"] = database.extrair_tags_variante(cd["nome"])
        myp_por_base.setdefault(info_c["base_sem_regiao"], []).append(cd)

    itens_preview = []
    usados_yugi = set()
    resumo = {"ok": 0, "atencao": 0, "sem_match": 0, "ja_no_myp": 0}

    for base, grupo_myp in myp_por_base.items():
        candidatos = yugi_por_base.get(base, [])
        usados_no_grupo = set()
        tem_base_com_mercado = any(
            (not x["_cod"]["sufixo"]) and ((x["qtd_mercado"] or 0) > 0)
            for x in grupo_myp
        )

        for cm in grupo_myp:
            melhor = None
            confianca = "SEM_MATCH"
            motivo = "Código não encontrado no CSV do Yugipedia"
            herdado_sufixo = False
            qtd_merc = cm["qtd_mercado"] or 0
            qtd_est = cm["qtd_estoque"] or 0
            sufixo = cm["_cod"]["sufixo"]

            if candidatos:
                mesma_tag = [
                    y for y in candidatos
                    if y["idx"] not in usados_no_grupo and set(y["tags"]) == cm["_tags"]
                ]
                if mesma_tag:
                    melhor = mesma_tag[0]
                    confianca = "OK"
                    motivo = "Código + variante confirmados" if cm["_tags"] else "Código confirmado"
                else:
                    if sufixo:
                        com_tag = [y for y in candidatos if y["idx"] not in usados_no_grupo and len(y["tags"]) > 0]
                        if com_tag:
                            melhor = com_tag[0]
                            confianca = "ATENCAO"
                            motivo = f"Casado por sufixo {sufixo} com variante do Yugipedia — conferir"
                    if not melhor:
                        restantes = [y for y in candidatos if y["idx"] not in usados_no_grupo]
                        if len(restantes) == 1 and len(grupo_myp) == 1:
                            melhor = restantes[0]
                            confianca = "ATENCAO"
                            motivo = "Casado pelo código base (variante diferente) — conferir"
                        elif len(candidatos) == 1 and not sufixo:
                            melhor = candidatos[0]
                            confianca = "ATENCAO"
                            motivo = "Mesmo código base com nome/tag diferente — conferir"
                        elif (
                            sufixo
                            and len(candidatos) == 1
                            and candidatos[0]["idx"] in usados_no_grupo
                            and not candidatos[0]["tags"]
                        ):
                            melhor = candidatos[0]
                            confianca = "ATENCAO"
                            herdado_sufixo = True
                            if qtd_merc == 0:
                                motivo = f"Sufixo {sufixo} sem linha separada no Yugipedia (0 ofertas no MYP — provável entrada legada/fantasma)"
                            else:
                                motivo = f"Sufixo {sufixo} sem linha separada no Yugipedia — herdado da carta base (conferir raridade)"

            if melhor:
                usados_no_grupo.add(melhor["idx"])
                usados_yugi.add(melhor["idx"])
                if melhor["tem_nao_mapeada"] and confianca == "OK":
                    confianca = "ATENCAO"
                    motivo = "Contém raridade não encontrada nas opções do MYP"

            ja_myp = bool(cm["ja_no_myp"])
            if ja_myp:
                resumo["ja_no_myp"] += 1

            if confianca == "OK":
                resumo["ok"] += 1
            elif confianca == "ATENCAO":
                resumo["atencao"] += 1
            else:
                resumo["sem_match"] += 1

            rars_orig = melhor["raridades_originais"] if melhor else []
            rars_map = melhor["raridades_mapeadas"] if melhor else []
            if rars_map:
                rar_padrao = rars_map[-1] if (herdado_sufixo and len(rars_map) >= 2) else rars_map[0]
            else:
                rar_padrao = cm["raridade_atual"] or ""

            fantasma_myp = bool(sufixo) and (qtd_merc == 0) and tem_base_com_mercado
            aplicar_sugerido = bool(melhor)
            if fantasma_myp and qtd_est == 0:
                aplicar_sugerido = False

            itens_preview.append(
                {
                    "catalogo_id": cm["catalogo_id"],
                    "codigo_myp": cm["codigo"],
                    "nome_myp": cm["nome"],
                    "raridade_atual": cm["raridade_atual"] or "",
                    "ja_no_myp": ja_myp,
                    "qtd_estoque": qtd_est,
                    "qtd_mercado": qtd_merc,
                    "fantasma_myp": fantasma_myp,
                    "status": confianca,
                    "motivo": motivo,
                    "yugipedia_idx": melhor["idx"] if melhor else None,
                    "yugipedia_codigo": melhor["codigo"] if melhor else "",
                    "yugipedia_nome": melhor["nome"] if melhor else "",
                    "raridades_originais": rars_orig,
                    "raridades_mapeadas": rars_map,
                    "raridade_padrao": rar_padrao,
                    "tem_nao_mapeada": melhor["tem_nao_mapeada"] if melhor else False,
                    "aplicar_sugerido": aplicar_sugerido,
                    "atualizar_estoque_sugerido": bool(melhor) and (not ja_myp),
                }
            )

    yugi_sobrando = [y for y in yugi_entradas if y["idx"] not in usados_yugi]
    resumo["yugipedia_sobrando"] = len(yugi_sobrando)

    return {
        "tipo": "YUGIPEDIA_PREVIEW",
        "colecao_id": col_id,
        "colecao_slug": col_slug,
        "opcoes_raridades_myp": opcoes_raridades,
        "raridades_nao_mapeadas": raridades_nao_mapeadas,
        "resumo": resumo,
        "itens": itens_preview,
        "yugipedia_entradas": yugi_entradas,
    }
