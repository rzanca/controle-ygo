import json
import uuid
from decimal import Decimal, ROUND_HALF_UP

import database
from services import agora_iso
from services.livro_ofertas import (
    carregar_config_precificacao,
    carregar_mapa_livro,
    eh_codigo_multi_raridade,
    resolver_referencia_item,
)
from services.lote_estoque import gravar_undo_snapshot, montar_snapshot_item
from services.precificacao import calcular_preco_centavos, desempatar_precos_irmas


def analisar_defasagem_precos(
    conn,
    limite_abaixo_pct: float = 10.0,
    limite_acima_pct: float = 30.0,
    colecao_id: int | None = None,
    jogo: str = "",
) -> dict:
    """Cruza preço de venda vs. Livro MYP (ou Mín MYP) no estoque ativo e aponta defasagens."""
    sql = """
        SELECT
            e.id,
            e.catalogo_id,
            cat.colecao_id,
            c.nome_exibicao AS colecao_nome,
            COALESCE(NULLIF(c.jogo, ''), 'YGO') AS colecao_jogo,
            cat.codigo,
            cat.nome,
            cat.raridades_possiveis_json,
            e.idioma,
            e.qualidade,
            e.raridade,
            e.observacao,
            e.quantidade,
            cat.min_preco_centavos,
            cat.med_preco_centavos,
            e.preco_venda_centavos,
            e.sincronizado_myp,
            e.ja_no_myp
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        WHERE e.quantidade > 0
          AND e.preco_venda_centavos > 0
    """
    params: list = []
    if colecao_id is not None:
        sql += " AND cat.colecao_id = ?"
        params.append(colecao_id)
    jogo_norm = database.normalizar_jogo(jogo)
    if jogo_norm:
        sql += " AND c.jogo = ?"
        params.append(jogo_norm)

    rows = conn.execute(sql, params).fetchall()
    cfg = carregar_config_precificacao(conn)

    rar_por_cat: dict[int, set[str]] = {}
    cat_ids: list[int] = []
    for r in rows:
        cid = int(r["catalogo_id"])
        cat_ids.append(cid)
        rar_txt = (r["raridade"] or "").strip().lower()
        if rar_txt:
            rar_por_cat.setdefault(cid, set()).add(rar_txt)
    mapa_livro = carregar_mapa_livro(conn, cat_ids)

    lim_abaixo = -abs(Decimal(str(limite_abaixo_pct)))
    lim_acima = abs(Decimal(str(limite_acima_pct)))

    itens = []
    total_analisados = 0
    qtd_abaixo = 0
    qtd_acima = 0
    qtd_com_livro = 0
    qtd_baixa_liquidez = 0
    qtd_spike = 0
    diferenca_potencial_centavos = 0

    for r in rows:
        d = dict(r)
        cid = int(d["catalogo_id"])
        d["raridades_possiveis"] = json.loads(d.pop("raridades_possiveis_json", "[]") or "[]")
        d["qtd_raridades_estoque"] = len(rar_por_cat.get(cid, set()))
        eh_multi = eh_codigo_multi_raridade(d["raridades_possiveis"], d["qtd_raridades_estoque"])

        ref_info = resolver_referencia_item(
            mapa_livro.get(cid, []),
            d,
            base="auto_livro",
            cfg=cfg,
            ignorar_multi_raridade=False,
            ignorar_raridade_premium=False,
        )
        ref_val = ref_info["ref_centavos"]
        if not ref_val or ref_val <= 0:
            continue

        total_analisados += 1
        fonte_ref = ref_info["fonte_ref"]
        if fonte_ref == "LIVRO":
            qtd_com_livro += 1
        baixa_liq = bool(ref_info["baixa_liquidez"])
        if baixa_liq:
            qtd_baixa_liquidez += 1
        spike_pct = ref_info["spike_pct"]
        eh_spike = spike_pct is not None and spike_pct >= 30.0
        if eh_spike:
            qtd_spike += 1

        preco = int(d["preco_venda_centavos"])
        diff_dec = (Decimal(preco - int(ref_val)) * Decimal("100")) / Decimal(int(ref_val))

        if diff_dec <= lim_abaixo:
            alerta = "ABAIXO"
            qtd_abaixo += 1
            diferenca_potencial_centavos += (int(ref_val) - preco) * int(d["quantidade"])
        elif diff_dec >= lim_acima:
            # Evita falso positivo de ACIMA em multi-raridade sem livro de ofertas
            if fonte_ref != "LIVRO" and eh_multi:
                continue
            alerta = "ACIMA"
            qtd_acima += 1
        elif eh_spike:
            alerta = "SPIKE"
        else:
            continue

        diff_pct = float(diff_dec.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        variante = " / ".join(p for p in (d["idioma"], d["qualidade"], d["raridade"]) if p)

        itens.append({
            "id": d["id"],
            "colecao_id": d["colecao_id"],
            "colecao_nome": d["colecao_nome"],
            "colecao_jogo": d["colecao_jogo"],
            "codigo": d["codigo"],
            "nome": d["nome"],
            "variante": variante,
            "observacao": d["observacao"] or "",
            "quantidade": d["quantidade"],
            "min_preco_centavos": d["min_preco_centavos"],
            "med_preco_centavos": d["med_preco_centavos"],
            "ref_centavos": int(ref_val),
            "fonte_ref": fonte_ref,
            "fonte_label": ref_info["fonte_label"],
            "qtd_ofertas_livro": ref_info["qtd_ofertas_livro"],
            "baixa_liquidez": baixa_liq,
            "spike_pct": spike_pct,
            "eh_multi_raridade": eh_multi,
            "preco_venda_centavos": preco,
            "sincronizado_myp": d["sincronizado_myp"],
            "ja_no_myp": d["ja_no_myp"],
            "diff_pct": diff_pct,
            "alerta": alerta,
        })

    ordem_alerta = {"ABAIXO": 0, "SPIKE": 1, "ACIMA": 2}
    itens.sort(
        key=lambda x: (
            ordem_alerta.get(x["alerta"], 3),
            x["diff_pct"] if x["alerta"] == "ABAIXO" else -x["diff_pct"],
            x["codigo"] or "",
            x["id"],
        )
    )

    return {
        "resumo": {
            "total_analisados": total_analisados,
            "qtd_abaixo": qtd_abaixo,
            "qtd_acima": qtd_acima,
            "qtd_com_livro": qtd_com_livro,
            "qtd_baixa_liquidez": qtd_baixa_liquidez,
            "qtd_spike": qtd_spike,
            "diferenca_potencial_centavos": diferenca_potencial_centavos,
        },
        "itens": itens,
    }


def aplicar_reprecificacao_seletiva(
    conn,
    itens_ids: list[int],
    base: str,
    percentual: float,
    piso_centavos: int,
    arredondamento_centavos: int,
) -> dict:
    """Recalcula apenas os itens selecionados (com livro de ofertas e Undo) e marca pendentes MYP."""
    ids_unicos = list(dict.fromkeys(int(i) for i in itens_ids))
    if not ids_unicos:
        return {"atualizados": 0, "sem_referencia": 0, "desempatados": 0, "undo_token": None}

    placeholders = ",".join("?" for _ in ids_unicos)
    rows = conn.execute(
        f"""
        SELECT
            e.id, e.catalogo_id, e.idioma, e.qualidade, e.raridade, e.status,
            e.quantidade, e.preco_venda_centavos, e.observacao,
            e.precificado_auto, e.sincronizado_myp, e.entrada_estoque_em,
            cat.min_preco_centavos, cat.med_preco_centavos, cat.raridades_possiveis_json,
            COALESCE(NULLIF(c.jogo, ''), 'YGO') AS colecao_jogo
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        WHERE e.id IN ({placeholders})
        """,
        ids_unicos,
    ).fetchall()

    cfg = carregar_config_precificacao(conn)
    cat_ids = [int(r["catalogo_id"]) for r in rows]
    mapa_livro = carregar_mapa_livro(conn, cat_ids)

    agora = agora_iso()
    atualizados = 0
    sem_referencia = 0
    catalogo_ids: set[int] = set()
    snapshot_itens: list[dict] = []

    for r in rows:
        d = dict(r)
        cid = int(d["catalogo_id"])
        d["raridades_possiveis"] = json.loads(d.pop("raridades_possiveis_json", "[]") or "[]")
        ref_info = resolver_referencia_item(
            mapa_livro.get(cid, []),
            d,
            base=base,
            cfg=cfg,
            ignorar_multi_raridade=False,
            ignorar_raridade_premium=False,
        )
        ref = ref_info["ref_centavos"]
        if not ref or ref <= 0:
            sem_referencia += 1
            continue

        snapshot_itens.append(montar_snapshot_item(d, agora))
        novo = calcular_preco_centavos(ref, percentual, piso_centavos, arredondamento_centavos)
        conn.execute(
            """
            UPDATE estoque_itens
            SET preco_venda_centavos = ?, precificado_auto = 1, sincronizado_myp = 0, atualizado_em = ?
            WHERE id = ?
            """,
            (novo, agora, d["id"]),
        )
        atualizados += 1
        catalogo_ids.add(cid)

    undo_token = None
    if snapshot_itens:
        undo_token = str(uuid.uuid4())
        gravar_undo_snapshot(
            conn,
            undo_token,
            agora,
            f"Reprecificação radar ({atualizados} item(ns))",
            snapshot_itens,
        )

    desempatados = desempatar_precos_irmas(conn, catalogo_ids, agora)
    return {
        "atualizados": atualizados,
        "sem_referencia": sem_referencia,
        "desempatados": desempatados,
        "undo_token": undo_token,
    }
