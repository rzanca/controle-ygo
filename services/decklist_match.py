import re
import sqlite3

import database

_RE_CABECALHO_SECAO = re.compile(
    r"^(main\s*deck|extra\s*deck|side\s*deck|monsters?|spells?|traps?)\s*:?\s*$",
    re.IGNORECASE,
)
_RE_PASSCODE_YDK = re.compile(r"^\d{5,9}$")
_RE_CODIGO_CARTA = re.compile(
    r"^(?:yugioh[_\-\s]*|pokemon[_\-\s]*)?[A-Za-z0-9]{2,6}[-_][A-Za-z]{0,3}\d{1,4}(?:/\d+)?[A-Za-z0-9]*$",
    re.IGNORECASE,
)
_RE_PTCGL_LINHA = re.compile(
    r"^(.+?)\s+([A-Za-z0-9]{2,6})\s+(\d+(?:/\d+)?[A-Za-z]*)$"
)
_RE_QTD_INICIO_X = re.compile(r"^(\d+)\s*[xX]\s+(.+)$")
_RE_QTD_INICIO = re.compile(r"^(\d+)\s+(.+)$")
_RE_QTD_FIM_X = re.compile(r"^(.+?)\s+[xX]\s*(\d+)$")
_RE_QTD_FIM_PAREN = re.compile(r"^(.+?)\s*\((\d+)\)$")


def parsear_linhas_lista(texto: str) -> list[dict]:
    itens: list[dict] = []
    for raw in str(texto or "").splitlines():
        linha = raw.strip()
        if not linha:
            continue
        if linha.startswith("#") or linha.startswith("!"):
            continue
        if _RE_CABECALHO_SECAO.match(linha):
            continue

        limpa = re.sub(r"^[\-\*\•\u2022]+\s*", "", linha).strip()
        if not limpa:
            continue

        if _RE_PASSCODE_YDK.match(limpa):
            itens.append(
                {
                    "linha_original": raw.strip(),
                    "termo": limpa,
                    "qtd_pedida": 1,
                    "tipo": "YDK_PASSCODE",
                }
            )
            continue

        qtd = 1
        termo = limpa

        m = _RE_QTD_INICIO_X.match(limpa)
        if m:
            qtd = max(1, int(m.group(1)))
            termo = m.group(2).strip()
        else:
            m = _RE_QTD_FIM_X.match(limpa)
            if m:
                termo = m.group(1).strip()
                qtd = max(1, int(m.group(2)))
            else:
                m = _RE_QTD_FIM_PAREN.match(limpa)
                if m:
                    termo = m.group(1).strip()
                    qtd = max(1, int(m.group(2)))
                else:
                    m = _RE_QTD_INICIO.match(limpa)
                    if m:
                        qtd = max(1, int(m.group(1)))
                        termo = m.group(2).strip()

        if not termo:
            continue

        tipo = "CODIGO" if _RE_CODIGO_CARTA.match(termo) else "NOME"
        codigo_pkm = ""
        nome_pkm = ""
        if tipo == "NOME":
            m_ptcgl = _RE_PTCGL_LINHA.match(termo)
            if m_ptcgl:
                nome_pkm = m_ptcgl.group(1).strip()
                codigo_pkm = f"{m_ptcgl.group(2).upper()}-{m_ptcgl.group(3).upper()}"
                tipo = "PKM_PTCGL"
        itens.append(
            {
                "linha_original": raw.strip(),
                "termo": termo,
                "qtd_pedida": qtd,
                "tipo": tipo,
                "codigo_pkm": codigo_pkm,
                "nome_pkm": nome_pkm,
            }
        )

    return itens


def _carregar_estoque_ativo(conn: sqlite3.Connection, apenas_com_preco: bool) -> list[dict]:
    rows = conn.execute(
        """
        SELECT
            e.id AS estoque_item_id,
            e.idioma,
            e.qualidade,
            e.raridade,
            e.observacao,
            e.quantidade,
            e.preco_venda_centavos,
            cat.codigo,
            cat.nome,
            c.nome_exibicao AS colecao_nome
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        WHERE e.quantidade > 0
        """
    ).fetchall()

    estoque = []
    for r in rows:
        preco = r["preco_venda_centavos"]
        if apenas_com_preco and (preco is None or preco <= 0):
            continue
        item = dict(r)
        item["_cod_info"] = database.normalizar_codigo_carta(item["codigo"])
        item["_cod_sem_total"] = re.sub(r"/\d+$", "", item["_cod_info"]["exato"])
        item["_nome_norm"] = database.normalizar_texto(item["nome"])
        item["_nomes_bilingues"] = [
            database.normalizar_texto(parte)
            for parte in str(item["nome"] or "").split(" / ")
            if database.normalizar_texto(parte)
        ]
        estoque.append(item)
    return estoque


def _ordenar_candidatos(candidatos: list[dict]) -> list[dict]:
    return sorted(
        candidatos,
        key=lambda c: (
            1 if (c["preco_venda_centavos"] is None or c["preco_venda_centavos"] <= 0) else 0,
            c["preco_venda_centavos"] or 0,
            -c["quantidade"],
            c["estoque_item_id"],
        ),
    )


def _serializar_candidato(item: dict) -> dict:
    return {
        "estoque_item_id": item["estoque_item_id"],
        "codigo": item["codigo"],
        "nome": item["nome"],
        "colecao_nome": item["colecao_nome"],
        "idioma": item["idioma"],
        "qualidade": item["qualidade"],
        "raridade": item["raridade"],
        "observacao": item["observacao"],
        "quantidade": item["quantidade"],
        "preco_venda_centavos": item["preco_venda_centavos"],
    }


def casar_lista_estoque(
    conn: sqlite3.Connection,
    texto: str,
    apenas_com_preco: bool = False,
) -> dict:
    linhas = parsear_linhas_lista(texto)
    estoque = _carregar_estoque_ativo(conn, apenas_com_preco)

    itens_out: list[dict] = []
    encontradas = 0
    parciais = 0
    nao_encontradas = 0
    ydk_passcodes = 0
    total_unidades_atendiveis = 0
    subtotal_estimado_centavos = 0

    for linha in linhas:
        termo = linha["termo"]
        qtd_pedida = linha["qtd_pedida"]

        if linha["tipo"] == "YDK_PASSCODE":
            ydk_passcodes += 1
            itens_out.append(
                {
                    "linha_original": linha["linha_original"],
                    "termo": termo,
                    "qtd_pedida": qtd_pedida,
                    "status": "YDK_PASSCODE",
                    "candidatos": [],
                }
            )
            continue

        termo_cod = database.normalizar_codigo_carta(linha["codigo_pkm"] or termo)
        termo_cod_sem_total = re.sub(r"/\d+$", "", termo_cod["exato"])
        termo_norm = database.normalizar_texto(linha["nome_pkm"] or termo)

        # 1. Match exato de código normalizado (YGO ou PKM SET-num com/sem /total)
        candidatos = [
            it
            for it in estoque
            if (
                termo_cod["exato"] == it["_cod_info"]["exato"]
                or (
                    linha["tipo"] in ("CODIGO", "PKM_PTCGL")
                    and (
                        termo_cod["base"] == it["_cod_info"]["base"]
                        or termo_cod["base_sem_regiao"] == it["_cod_info"]["base_sem_regiao"]
                        or termo_cod_sem_total == it["_cod_sem_total"]
                    )
                )
            )
        ]

        # 2. Match exato de nome normalizado (suportando nomes bilingues "EN / PT")
        if not candidatos and termo_norm:
            candidatos = [
                it
                for it in estoque
                if it["_nome_norm"] == termo_norm or termo_norm in it["_nomes_bilingues"]
            ]

        # 3. Match parcial de nome
        if not candidatos and termo_norm and len(termo_norm) >= 2:
            candidatos = [it for it in estoque if termo_norm in it["_nome_norm"]]

        ordenados = _ordenar_candidatos(candidatos)
        total_disp = sum(c["quantidade"] for c in ordenados)

        if not ordenados:
            status = "NAO_ENCONTRADA"
            nao_encontradas += 1
        elif total_disp >= qtd_pedida:
            status = "ENCONTRADA"
            encontradas += 1
        else:
            status = "PARCIAL"
            parciais += 1

        atendiveis = min(qtd_pedida, total_disp)
        total_unidades_atendiveis += atendiveis

        restante = atendiveis
        for cand in ordenados:
            if restante <= 0:
                break
            usar = min(restante, cand["quantidade"])
            subtotal_estimado_centavos += usar * (cand["preco_venda_centavos"] or 0)
            restante -= usar

        itens_out.append(
            {
                "linha_original": linha["linha_original"],
                "termo": termo,
                "qtd_pedida": qtd_pedida,
                "status": status,
                "candidatos": [_serializar_candidato(c) for c in ordenados],
            }
        )

    return {
        "resumo": {
            "total_linhas": len(linhas),
            "encontradas": encontradas,
            "parciais": parciais,
            "nao_encontradas": nao_encontradas,
            "ydk_passcodes": ydk_passcodes,
            "total_unidades_atendiveis": total_unidades_atendiveis,
            "subtotal_estimado_centavos": subtotal_estimado_centavos,
        },
        "itens": itens_out,
    }
