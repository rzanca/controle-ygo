import json
import uuid
from decimal import Decimal, ROUND_HALF_UP

from schemas import PrecificacaoLote
from services import agora_iso
from services.livro_ofertas import (
    carregar_config_precificacao,
    carregar_mapa_livro,
    resolver_referencia_item,
)


def calcular_preco_centavos(
    referencia_centavos: int,
    percentual: float,
    piso_centavos: int = 50,
    arredondamento_centavos: int = 10,
) -> int:
    """Calcula novo preço em centavos inteiros usando Decimal + ROUND_HALF_UP."""
    fator = Decimal("1") + (Decimal(str(percentual)) / Decimal("100"))
    novo_dec = (Decimal(referencia_centavos) * fator).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if arredondamento_centavos > 0:
        step = Decimal(arredondamento_centavos)
        novo_dec = (novo_dec / step).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * step
    novo = int(novo_dec)
    if piso_centavos > 0 and novo < piso_centavos:
        novo = piso_centavos
    return novo


def _calcular_liquido_estimado(preco_centavos: int, taxa_pct: float) -> int:
    if not preco_centavos or preco_centavos <= 0:
        return 0
    fator = Decimal("1") - (Decimal(str(taxa_pct)) / Decimal("100"))
    return int((Decimal(preco_centavos) * fator).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _selecionar_tier(ref_centavos: int, tiers: list[dict]) -> dict | None:
    if not tiers:
        return None
    for t in tiers:
        limite = t.get("ate_centavos")
        if limite is None or ref_centavos <= int(limite):
            return t
    return tiers[-1]


def calcular_preco_lote_item(
    item: dict,
    modo: str,
    percentual: float = 0.0,
    valor_centavos: int = 0,
    piso_centavos: int = 50,
    arredondamento_centavos: int = 10,
) -> tuple[int | None, str | None, bool]:
    """Calcula preço em lote para 1 item; retorna (novo_centavos, motivo_sem_ref, atingiu_piso)."""
    piso = max(0, int(piso_centavos))
    if modo == "base_min":
        ref = item.get("min_preco_centavos")
        if not ref or ref <= 0:
            return None, "sem_min_myp", False
        bruto = calcular_preco_centavos(ref, percentual, 0, arredondamento_centavos)
    elif modo == "base_med":
        ref = item.get("med_preco_centavos")
        if not ref or ref <= 0:
            return None, "sem_med_myp", False
        bruto = calcular_preco_centavos(ref, percentual, 0, arredondamento_centavos)
    elif modo == "percentual_atual":
        ref = item.get("preco_venda_centavos")
        if not ref or ref <= 0:
            return None, "sem_preco_atual", False
        bruto = calcular_preco_centavos(ref, percentual, 0, arredondamento_centavos)
    elif modo == "delta_centavos":
        ref = item.get("preco_venda_centavos")
        if not ref or ref <= 0:
            return None, "sem_preco_atual", False
        bruto = int(ref) + int(valor_centavos)
    elif modo == "fixo_centavos":
        bruto = int(valor_centavos)
    else:
        raise ValueError(f"Modo de reprecificação inválido: {modo}")

    atingiu_piso = False
    novo = max(0, bruto)
    if piso > 0 and novo < piso:
        novo = piso
        atingiu_piso = True
    return novo, None, atingiu_piso


def desempatar_precos_irmas(conn, catalogo_ids: set[int], agora: str) -> int:
    """Evita colisão de preço entre linhas irmãs ativas da mesma variante comercial (+1 centavo)."""
    ids_limpos = sorted({int(cid) for cid in catalogo_ids if cid is not None})
    if not ids_limpos:
        return 0

    placeholders = ",".join("?" for _ in ids_limpos)
    rows = conn.execute(
        f"""
        SELECT id, catalogo_id, idioma, qualidade, raridade, status, preco_venda_centavos
        FROM estoque_itens
        WHERE catalogo_id IN ({placeholders})
          AND quantidade > 0
          AND preco_venda_centavos IS NOT NULL
          AND preco_venda_centavos > 0
        ORDER BY id ASC
        """,
        ids_limpos,
    ).fetchall()

    grupos: dict[tuple[int, str, str, str, str], list[dict]] = {}
    for r in rows:
        chave = (
            int(r["catalogo_id"]),
            (r["idioma"] or "").strip().lower(),
            (r["qualidade"] or "").strip().lower(),
            (r["raridade"] or "").strip().lower(),
            (r["status"] or "").strip().lower(),
        )
        grupos.setdefault(chave, []).append(dict(r))

    desempatados = 0
    for grupo in grupos.values():
        if len(grupo) < 2:
            continue
        usados: set[int] = set()
        for item in grupo:
            preco = int(item["preco_venda_centavos"])
            if preco in usados:
                novo = preco + 1
                while novo in usados:
                    novo += 1
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET preco_venda_centavos = ?, sincronizado_myp = 0, atualizado_em = ?
                    WHERE id = ?
                    """,
                    (novo, agora, item["id"]),
                )
                usados.add(novo)
                desempatados += 1
            else:
                usados.add(preco)

    return desempatados


def simular_precificacao_lote(conn, colecao_id: int, body: PrecificacaoLote) -> dict:
    """Simula precificação em lote com travas anti-prejuízo, livro de ofertas e tiers."""
    cfg = carregar_config_precificacao(conn)
    taxa_pct = float(cfg.get("taxa_myp_pct", 11.0))
    usar_tiers = bool(body.usar_tiers)
    tiers = cfg.get("tiers") or []

    rows = conn.execute(
        """
        SELECT
            e.id, e.catalogo_id, e.idioma, e.qualidade, e.raridade, e.status,
            e.quantidade, e.preco_venda_centavos, e.observacao,
            e.precificado_auto, e.sincronizado_myp, e.entrada_estoque_em,
            cat.codigo, cat.nome, cat.min_preco_centavos, cat.med_preco_centavos,
            cat.raridades_possiveis_json,
            COALESCE(NULLIF(c.jogo, ''), 'YGO') AS colecao_jogo
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        WHERE cat.colecao_id = ? AND e.quantidade > 0
        ORDER BY cat.codigo ASC, e.id ASC
        """,
        (colecao_id,),
    ).fetchall()

    # Conta raridades distintas por catalogo_id no estoque ativo
    rar_por_cat: dict[int, set[str]] = {}
    cat_ids: list[int] = []
    for r in rows:
        cid = int(r["catalogo_id"])
        cat_ids.append(cid)
        rar_txt = (r["raridade"] or "").strip().lower()
        if rar_txt:
            rar_por_cat.setdefault(cid, set()).add(rar_txt)
    mapa_livro = carregar_mapa_livro(conn, cat_ids)

    resumo = {
        "total_avaliados": 0,
        "a_aplicar": 0,
        "sem_referencia": 0,
        "pulados_multi_raridade": 0,
        "pulados_premium": 0,
        "pulados_queda": 0,
        "pulados_manuais": 0,
        "revisao_manual": 0,
    }
    itens_out: list[dict] = []

    for r in rows:
        d = dict(r)
        cid = int(d["catalogo_id"])
        preco_atual = d.get("preco_venda_centavos")
        tem_preco = bool(preco_atual and int(preco_atual) > 0)
        prec_auto = int(d.get("precificado_auto") or 0)

        if body.escopo == "sem_preco" and tem_preco:
            continue
        if body.escopo == "auto_e_sem_preco" and tem_preco and prec_auto == 0:
            resumo["pulados_manuais"] += 1
            continue
        if body.preservar_manuais and tem_preco and prec_auto == 0:
            resumo["pulados_manuais"] += 1
            continue

        resumo["total_avaliados"] += 1
        d["raridades_possiveis"] = json.loads(d.pop("raridades_possiveis_json", "[]") or "[]")
        d["qtd_raridades_estoque"] = len(rar_por_cat.get(cid, set()))

        ref_info = resolver_referencia_item(
            mapa_livro.get(cid, []),
            d,
            body.base,
            cfg,
            ignorar_multi_raridade=bool(body.ignorar_multi_raridade),
            ignorar_raridade_premium=bool(body.ignorar_raridade_premium),
        )

        ref_val = ref_info["ref_centavos"]
        bloqueio = ref_info["bloqueio"]
        status = "APLICAR"
        motivo = ""
        novo_preco = None
        variacao_pct = None
        tier_nome = ""

        if bloqueio == "BLOQUEADO_MULTI_RARIDADE":
            status = "BLOQUEADO_MULTI_RARIDADE"
            motivo = "Código com 2+ raridades sem livro de ofertas"
            resumo["pulados_multi_raridade"] += 1
        elif bloqueio == "BLOQUEADO_RARIDADE_PREMIUM":
            status = "BLOQUEADO_RARIDADE_PREMIUM"
            motivo = "Raridade premium protegida sem livro"
            resumo["pulados_premium"] += 1
        elif not ref_val or ref_val <= 0:
            status = "SEM_REFERENCIA"
            motivo = "Sem cotação disponível para a base escolhida"
            resumo["sem_referencia"] += 1
        else:
            pct = body.percentual
            piso = body.piso_centavos
            arred = body.arredondamento_centavos
            if usar_tiers and tiers:
                tier = _selecionar_tier(ref_val, tiers)
                if tier:
                    tier_nome = tier.get("nome") or ""
                    if tier.get("revisao_manual"):
                        status = "REVISAO_MANUAL"
                        motivo = f"Faixa '{tier_nome}' exige revisão manual"
                        resumo["revisao_manual"] += 1
                    else:
                        tier_base = tier.get("base") or body.base
                        if tier_base != body.base:
                            ref_t = resolver_referencia_item(
                                mapa_livro.get(cid, []),
                                d,
                                tier_base,
                                cfg,
                                ignorar_multi_raridade=bool(body.ignorar_multi_raridade),
                                ignorar_raridade_premium=bool(body.ignorar_raridade_premium),
                            )
                            if ref_t["ref_centavos"]:
                                ref_info = ref_t
                                ref_val = ref_t["ref_centavos"]
                        pct = float(tier.get("percentual", pct))
                        piso = int(tier.get("piso_centavos", piso))
                        arred = int(tier.get("arredondamento_centavos", arred))

            if status == "APLICAR":
                novo_preco = calcular_preco_centavos(ref_val, pct, piso, arred)
                if tem_preco and int(preco_atual) > 0:
                    variacao_pct = float(
                        ((Decimal(novo_preco - int(preco_atual)) * Decimal("100")) / Decimal(int(preco_atual))).quantize(
                            Decimal("0.1"), rounding=ROUND_HALF_UP
                        )
                    )
                    if body.max_queda_pct is not None and variacao_pct < -abs(float(body.max_queda_pct)):
                        status = "BLOQUEADO_QUEDA"
                        motivo = f"Queda de {variacao_pct:.1f}% acima do limite (-{abs(float(body.max_queda_pct)):.1f}%)"
                        resumo["pulados_queda"] += 1

        if status == "APLICAR":
            resumo["a_aplicar"] += 1

        variante = " / ".join(p for p in (d.get("idioma"), d.get("qualidade"), d.get("raridade")) if p)
        itens_out.append({
            "id": int(d["id"]),
            "catalogo_id": cid,
            "codigo": d.get("codigo") or "",
            "nome": d.get("nome") or "",
            "variante": variante,
            "quantidade": int(d.get("quantidade") or 0),
            "preco_atual_centavos": int(preco_atual) if tem_preco else None,
            "ref_centavos": ref_val,
            "fonte_ref": ref_info["fonte_ref"],
            "fonte_label": ref_info["fonte_label"],
            "novo_preco_centavos": novo_preco,
            "liquido_estimado_centavos": _calcular_liquido_estimado(novo_preco, taxa_pct) if novo_preco else None,
            "variacao_pct": variacao_pct,
            "status": status,
            "motivo": motivo,
            "tier_nome": tier_nome,
            "baixa_liquidez": ref_info["baixa_liquidez"],
            "spike_pct": ref_info["spike_pct"],
            "eh_multi_raridade": ref_info["eh_multi_raridade"],
            "precificado_auto": prec_auto,
            "_raw": d,
        })

    return {
        "colecao_id": colecao_id,
        "taxa_myp_pct": taxa_pct,
        "resumo": resumo,
        "itens": itens_out,
    }


def aplicar_precificacao_lote(conn, colecao_id: int, body: PrecificacaoLote) -> dict:
    """Calcula e aplica preço de venda em lote com travas, livro de ofertas e Undo."""
    from services.lote_estoque import gravar_undo_snapshot, montar_snapshot_item

    sim = simular_precificacao_lote(conn, colecao_id, body)
    permitidos = set(int(i) for i in body.itens_ids_permitidos) if body.itens_ids_permitidos is not None else None
    agora = agora_iso()

    atualizados = 0
    catalogo_ids: set[int] = set()
    snapshot_itens: list[dict] = []

    for it in sim["itens"]:
        item_id = int(it["id"])
        novo = it.get("novo_preco_centavos")
        if not novo or novo <= 0:
            continue
        if permitidos is not None:
            if item_id not in permitidos:
                continue
        elif it["status"] != "APLICAR":
            continue

        snapshot_itens.append(montar_snapshot_item(it["_raw"], agora))
        conn.execute(
            """
            UPDATE estoque_itens
            SET preco_venda_centavos = ?, precificado_auto = 1, sincronizado_myp = 0, atualizado_em = ?
            WHERE id = ?
            """,
            (int(novo), agora, item_id),
        )
        atualizados += 1
        catalogo_ids.add(int(it["catalogo_id"]))

    undo_token = None
    if snapshot_itens:
        undo_token = str(uuid.uuid4())
        gravar_undo_snapshot(
            conn,
            undo_token,
            agora,
            f"Precificação em lote ({atualizados} item(ns))",
            snapshot_itens,
        )

    desempatados = desempatar_precos_irmas(conn, catalogo_ids, agora)
    res = sim["resumo"]
    return {
        "atualizados": atualizados,
        "sem_referencia": res["sem_referencia"],
        "desempatados": desempatados,
        "pulados_multi_raridade": res["pulados_multi_raridade"],
        "pulados_premium": res["pulados_premium"],
        "pulados_queda": res["pulados_queda"],
        "pulados_manuais": res["pulados_manuais"],
        "revisao_manual": res["revisao_manual"],
        "undo_token": undo_token,
    }
