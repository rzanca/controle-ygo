import database
from schemas import PedidoMypImportIn, PedidoMypItemIn


def _norm(val: str) -> str:
    return str(val or "").strip().lower()


def _mesma_variante(row, item: PedidoMypItemIn) -> bool:
    if item.idioma and _norm(row["idioma"]) != _norm(item.idioma):
        return False
    if item.qualidade and _norm(row["qualidade"]) != _norm(item.qualidade):
        return False
    if item.raridade and _norm(row["raridade"]) != _norm(item.raridade):
        return False
    return True


def _buscar_candidatos_disponiveis(conn) -> list[dict]:
    rows = conn.execute(
        """
        SELECT
            e.id, e.catalogo_id, e.idestoque_myp, e.idioma, e.qualidade, e.raridade,
            e.quantidade, e.preco_venda_centavos, e.observacao,
            cat.idproduto, cat.codigo, cat.nome,
            c.nome_exibicao AS colecao
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        WHERE e.quantidade > 0
        ORDER BY e.id ASC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def _resolver_item(candidatos: list[dict], alocados: dict[int, int], item: PedidoMypItemIn) -> dict:
    def saldo_disp(row: dict) -> int:
        return max(0, (row["quantidade"] or 0) - alocados.get(row["id"], 0))

    disponiveis = [r for r in candidatos if saldo_disp(r) > 0]
    escolhido = None
    match_nivel = ""
    parcial = False

    # Nível 1: idestoque_myp exato
    id_est = str(item.idestoque_myp or "").strip()
    if id_est:
        escolhido = next((r for r in disponiveis if str(r.get("idestoque_myp") or "").strip() == id_est), None)
        if escolhido:
            match_nivel = "ID_ESTOQUE_MYP"

    # Nível 2: idproduto + mesma variante (desempata por preço unitário se houver múltiplas linhas)
    id_prod = str(item.idproduto or "").strip()
    if not escolhido and id_prod:
        mesmo_prod = [r for r in disponiveis if str(r.get("idproduto") or "").strip() == id_prod]
        vars_prod = [r for r in mesmo_prod if _mesma_variante(r, item)]
        escolhido = next(
            (r for r in vars_prod if (r.get("preco_venda_centavos") or 0) == item.preco_unitario_centavos),
            vars_prod[0] if vars_prod else None,
        )
        if escolhido:
            match_nivel = "ID_PRODUTO_VARIANTE"

    # Nível 3: código (exato ou normalizado) + mesma variante (desempate por preço); fallback: mesma carta (PARCIAL)
    cod = str(item.codigo or "").strip()
    cod_norm = database.normalizar_codigo_carta(cod)["exato"] if cod else ""
    if not escolhido and cod:
        mesmo_cod = [
            r for r in disponiveis
            if _norm(r.get("codigo")) == _norm(cod)
            or (cod_norm and database.normalizar_codigo_carta(r.get("codigo"))["exato"] == cod_norm)
        ]
        vars_cod = [r for r in mesmo_cod if _mesma_variante(r, item)]
        escolhido = next(
            (r for r in vars_cod if (r.get("preco_venda_centavos") or 0) == item.preco_unitario_centavos),
            vars_cod[0] if vars_cod else None,
        )
        if escolhido:
            match_nivel = "CODIGO_VARIANTE"
        elif mesmo_cod:
            escolhido = mesmo_cod[0]
            match_nivel = "PARCIAL"
            parcial = True

    # Fallback final por idproduto com outra variante (PARCIAL)
    if not escolhido and id_prod:
        mesmo_prod = [r for r in disponiveis if str(r.get("idproduto") or "").strip() == id_prod]
        if mesmo_prod:
            escolhido = mesmo_prod[0]
            match_nivel = "PARCIAL"
            parcial = True

    item_myp_info = {
        "idestoque_myp": item.idestoque_myp,
        "idproduto": item.idproduto,
        "codigo": item.codigo,
        "nome": item.nome,
        "idioma": item.idioma,
        "qualidade": item.qualidade,
        "raridade": item.raridade,
    }

    if not escolhido:
        return {
            "status_match": "NAO_ENCONTRADO",
            "match_nivel": "NENHUM",
            "estoque_item": None,
            "quantidade_pedida": item.quantidade,
            "preco_unitario_centavos": item.preco_unitario_centavos,
            "aviso": "Carta não encontrada no estoque local com saldo > 0.",
            "item_myp": item_myp_info,
        }

    disp = saldo_disp(escolhido)
    qtd_pedida = max(1, int(item.quantidade or 1))
    qtd_alocar = min(disp, qtd_pedida)
    alocados[escolhido["id"]] = alocados.get(escolhido["id"], 0) + qtd_alocar

    if disp < qtd_pedida:
        status_match = "ESTOQUE_INSUFICIENTE"
        aviso = f"Pedido pede {qtd_pedida}x, mas só há {disp}x disponível no estoque local."
    elif parcial:
        status_match = "PARCIAL"
        aviso = "Variante diferente da informada no pedido; revise antes de finalizar."
    else:
        status_match = "EXATO"
        aviso = ""

    return {
        "status_match": status_match,
        "match_nivel": match_nivel,
        "estoque_item": {
            "id": escolhido["id"],
            "codigo": escolhido["codigo"],
            "nome": escolhido["nome"],
            "idioma": escolhido["idioma"],
            "qualidade": escolhido["qualidade"],
            "raridade": escolhido["raridade"],
            "observacao": escolhido["observacao"] or "",
            "colecao": escolhido["colecao"],
            "quantidade": disp,
            "preco_venda_centavos": escolhido["preco_venda_centavos"],
        },
        "quantidade_pedida": qtd_pedida,
        "preco_unitario_centavos": item.preco_unitario_centavos,
        "aviso": aviso,
        "item_myp": item_myp_info,
    }


def resolver_pedido_myp(conn, payload: PedidoMypImportIn) -> dict:
    pedido_id = str(payload.pedido_id or "").strip()

    venda_existente_id = None
    if pedido_id:
        dup_row = conn.execute(
            "SELECT id FROM vendas WHERE observacao LIKE ? ORDER BY id DESC LIMIT 1",
            (f"%Pedido MYP #{pedido_id}%",),
        ).fetchone()
        if dup_row:
            venda_existente_id = dup_row["id"]

    cliente_match = None
    apelido = str(payload.comprador.apelido_myp or "").strip()
    nome = str(payload.comprador.nome or "").strip()
    if apelido:
        cli = conn.execute(
            "SELECT id, nome, apelido_myp, cidade FROM clientes WHERE LOWER(apelido_myp) = LOWER(?)",
            (apelido,),
        ).fetchone()
        if cli:
            cliente_match = dict(cli)
    if not cliente_match and nome:
        cli = conn.execute(
            "SELECT id, nome, apelido_myp, cidade FROM clientes WHERE LOWER(nome) = LOWER(?)",
            (nome,),
        ).fetchone()
        if cli:
            cliente_match = dict(cli)

    if cliente_match:
        atualizacoes = {}
        cli_full = conn.execute("SELECT * FROM clientes WHERE id = ?", (cliente_match["id"],)).fetchone()
        if cli_full:
            for campo in ("cpf", "email", "cep", "logradouro", "numero", "complemento", "bairro", "uf", "cidade"):
                val_novo = str(getattr(payload.comprador, campo, "") or "").strip()
                if val_novo and not str(cli_full[campo] or "").strip():
                    atualizacoes[campo] = val_novo.upper() if campo == "uf" else val_novo
            if atualizacoes:
                sets = ", ".join(f"{k} = ?" for k in atualizacoes)
                conn.execute(f"UPDATE clientes SET {sets} WHERE id = ?", [*atualizacoes.values(), cliente_match["id"]])

    candidatos = _buscar_candidatos_disponiveis(conn)
    alocados: dict[int, int] = {}
    itens_resolvidos = [_resolver_item(candidatos, alocados, it) for it in payload.itens]

    modalidade = str(payload.valores.frete_modalidade or "").strip()
    obs_sugerida = f"Pedido MYP #{pedido_id}" if pedido_id else "Pedido MYP"
    if modalidade:
        obs_sugerida += f" | Frete: {modalidade}"

    return {
        "pedido_id": pedido_id,
        "data": payload.data,
        "status_pagamento": "PAGO" if str(payload.status_pagamento).upper() == "PAGO" else "PENDENTE",
        "duplicado": venda_existente_id is not None,
        "venda_existente_id": venda_existente_id,
        "cliente_match": cliente_match,
        "comprador_sugerido": {
            "nome": nome,
            "apelido_myp": apelido,
            "cidade": str(payload.comprador.cidade or "").strip(),
            "cpf": str(payload.comprador.cpf or "").strip(),
            "email": str(payload.comprador.email or "").strip(),
            "cep": str(payload.comprador.cep or "").strip(),
            "logradouro": str(payload.comprador.logradouro or "").strip(),
            "numero": str(payload.comprador.numero or "").strip(),
            "complemento": str(payload.comprador.complemento or "").strip(),
            "bairro": str(payload.comprador.bairro or "").strip(),
            "uf": str(payload.comprador.uf or "").strip().upper(),
        },
        "rastreio": {
            "codigo_rastreio": str(payload.rastreio.codigo_rastreio or "").strip() if payload.rastreio else "",
            "transportadora": str(payload.rastreio.transportadora or "").strip() if payload.rastreio else "",
        },
        "valores": payload.valores.model_dump(),
        "observacao_sugerida": obs_sugerida,
        "itens": itens_resolvidos,
    }
