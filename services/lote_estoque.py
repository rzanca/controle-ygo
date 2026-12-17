from datetime import datetime
import json
from uuid import uuid4

from services.precificacao import calcular_preco_lote_item, desempatar_precos_irmas


def _agora_preciso_iso() -> str:
    return datetime.now().isoformat(timespec="microseconds")

CAMPOS_COMERCIAIS = frozenset({
    "idioma",
    "qualidade",
    "raridade",
    "status",
    "quantidade",
    "preco_venda_centavos",
})


class SnapshotNaoEncontradoError(Exception):
    pass


class ConflitoUndoError(Exception):
    def __init__(self, conflitos: list[dict]):
        super().__init__("Itens modificados manualmente após a aplicação do lote.")
        self.conflitos = conflitos


def _resolver_observacao(atual: str, modo: str | None, texto: str | None) -> str:
    atual_str = atual or ""
    if modo == "limpar":
        return ""
    novo_txt = (texto or "").strip()
    if not novo_txt:
        return atual_str
    if modo == "anexar":
        if not atual_str.strip():
            return novo_txt
        partes = [p.strip().lower() for p in atual_str.split("|")]
        if novo_txt.lower() in partes or atual_str.strip().lower().endswith(novo_txt.lower()):
            return atual_str
        return f"{atual_str.strip()} | {novo_txt}"
    return novo_txt


def _resolver_quantidade(atual: int, modo: str | None, valor: int | None) -> int:
    if modo == "zerar":
        return 0
    if modo == "somar":
        return max(0, int(atual) + int(valor or 0))
    if modo == "definir":
        return max(0, int(valor if valor is not None else atual))
    return int(atual)


def _carregar_itens_lote(conn, itens_ids: list[int]) -> list[dict]:
    ids_unicos = list(dict.fromkeys(int(i) for i in itens_ids if i is not None))
    if not ids_unicos:
        return []
    placeholders = ",".join("?" for _ in ids_unicos)
    rows = conn.execute(
        f"""
        SELECT
            e.id, e.catalogo_id, e.idioma, e.qualidade, e.raridade, e.status,
            e.quantidade, e.preco_venda_centavos, e.observacao,
            e.precificado_auto, e.ja_no_myp, e.sincronizado_myp, e.atualizado_em,
            e.entrada_estoque_em,
            cat.codigo, cat.nome, cat.min_preco_centavos, cat.med_preco_centavos
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        WHERE e.id IN ({placeholders})
        """,
        ids_unicos,
    ).fetchall()
    por_id = {r["id"]: dict(r) for r in rows}
    return [por_id[i] for i in ids_unicos if i in por_id]


def _fmt_valor_amostra(campo: str, val) -> str:
    if campo == "preco_venda_centavos":
        if val is None or val <= 0:
            return "—"
        return f"R$ {val / 100:.2f}".replace(".", ",")
    if val is None or val == "":
        return "—"
    return str(val)


def _planejar_lote(conn, body) -> tuple[dict, list[dict]]:
    itens = _carregar_itens_lote(conn, body.itens_ids)
    afetados: list[dict] = []
    amostra: list[dict] = []
    ficarao_pendentes_myp = 0
    mantem_sync_myp = 0
    sem_ref_count = 0
    piso_count = 0

    for item in itens:
        entrada_atual = item.get("entrada_estoque_em") or ""
        novo = {
            "idioma": item["idioma"] or "",
            "qualidade": item["qualidade"] or "",
            "raridade": item["raridade"] or "",
            "status": item["status"] or "",
            "quantidade": int(item["quantidade"] or 0),
            "preco_venda_centavos": item["preco_venda_centavos"],
            "observacao": item["observacao"] or "",
            "precificado_auto": int(item["precificado_auto"] or 0),
            "entrada_estoque_em": entrada_atual,
        }

        if body.modo_observacao is not None or body.observacao is not None:
            modo_obs = body.modo_observacao or "substituir"
            novo["observacao"] = _resolver_observacao(novo["observacao"], modo_obs, body.observacao)

        for attr in ("idioma", "qualidade", "raridade", "status"):
            val = getattr(body, attr, None)
            if val is not None and val.strip() != "":
                novo[attr] = val.strip()

        if body.quantidade_modo is not None:
            novo["quantidade"] = _resolver_quantidade(novo["quantidade"], body.quantidade_modo, body.quantidade_valor)

        if body.reprecificar is not None:
            rep = body.reprecificar
            calc, motivo_sem_ref, atingiu_piso = calcular_preco_lote_item(
                item,
                modo=rep.modo,
                percentual=rep.percentual,
                valor_centavos=rep.valor_centavos,
                piso_centavos=rep.piso_centavos,
                arredondamento_centavos=rep.arredondamento_centavos,
            )
            if motivo_sem_ref:
                sem_ref_count += 1
            elif calc is not None:
                if atingiu_piso:
                    piso_count += 1
                if calc != item["preco_venda_centavos"]:
                    novo["preco_venda_centavos"] = calc
                    novo["precificado_auto"] = 1 if rep.modo in ("base_min", "base_med") else 0

        mudancas = []
        alterou_comercial = False
        for campo in ("observacao", "idioma", "qualidade", "raridade", "status", "quantidade", "preco_venda_centavos"):
            antes = item[campo] if campo != "observacao" else (item[campo] or "")
            depois = novo[campo]
            if antes != depois:
                mudancas.append({
                    "campo": campo,
                    "antes": _fmt_valor_amostra(campo, antes),
                    "depois": _fmt_valor_amostra(campo, depois),
                })
                if campo in CAMPOS_COMERCIAIS:
                    alterou_comercial = True

        nova_data_entrada = getattr(body, "entrada_estoque_em", None)
        if nova_data_entrada:
            atual_data_entrada = entrada_atual[:10]
            if atual_data_entrada != nova_data_entrada:
                novo["entrada_estoque_em"] = nova_data_entrada
                mudancas.append({
                    "campo": "entrada_estoque_em",
                    "antes": atual_data_entrada or "—",
                    "depois": nova_data_entrada,
                })

        if not mudancas:
            continue

        sync_atual = int(item["sincronizado_myp"])
        if alterou_comercial:
            qtd_mudou_apenas_para_zero = (
                len(mudancas) == 1
                and mudancas[0]["campo"] == "quantidade"
                and novo["quantidade"] == 0
                and int(item["ja_no_myp"] or 0) == 0
            )
            novo_sync = sync_atual if qtd_mudou_apenas_para_zero else 0
        else:
            novo_sync = sync_atual

        if novo_sync == 0 and (alterou_comercial or sync_atual == 0):
            ficarao_pendentes_myp += 1
        else:
            mantem_sync_myp += 1

        if len(amostra) < 10:
            amostra.append({
                "id": item["id"],
                "codigo": item["codigo"],
                "nome": item["nome"],
                "mudancas": mudancas,
            })

        afetados.append({
            "antes": item,
            "depois": {**novo, "sincronizado_myp": novo_sync},
        })

    avisos = []
    if sem_ref_count > 0:
        avisos.append(f"{sem_ref_count} item(ns) sem cotação/preço de referência mantiveram o preço atual.")
    if piso_count > 0:
        avisos.append(f"{piso_count} item(ns) atingiram o piso mínimo configurado.")

    resumo = {
        "total_selecionados": len(itens),
        "total_afetados": len(afetados),
        "total_sem_mudanca": len(itens) - len(afetados),
        "ficarao_pendentes_myp": ficarao_pendentes_myp,
        "mantem_sync_myp": mantem_sync_myp,
        "avisos": avisos,
        "amostra": amostra,
    }
    return resumo, afetados


def simular_lote_estoque(conn, body) -> dict:
    resumo, _ = _planejar_lote(conn, body)
    return resumo


def _descrever_lote(body, total_afetados: int) -> str:
    acoes = []
    if body.modo_observacao or body.observacao is not None:
        acoes.append("Pasta")
    if any(getattr(body, k, None) for k in ("idioma", "qualidade", "raridade", "status")):
        acoes.append("Atributos")
    if body.quantidade_modo:
        acoes.append("Quantidade")
    if body.reprecificar:
        acoes.append("Reprecificação")
    if getattr(body, "entrada_estoque_em", None):
        acoes.append("Data Entrada")
    rotulo = ", ".join(acoes) if acoes else "Edição"
    return f"Lote ({rotulo}) em {total_afetados} item(ns)"


def montar_snapshot_item(a: dict, agora: str) -> dict:
    """Serializa um registro de estoque_itens no formato esperado por desfazer_ultimo_lote."""
    return {
        "id": a["id"],
        "idioma": a["idioma"] or "",
        "qualidade": a["qualidade"] or "",
        "raridade": a["raridade"] or "",
        "status": a["status"] or "",
        "quantidade": int(a["quantidade"] or 0),
        "preco_venda_centavos": a["preco_venda_centavos"],
        "observacao": a["observacao"] or "",
        "sincronizado_myp": int(a["sincronizado_myp"]),
        "precificado_auto": int(a["precificado_auto"] or 0),
        "entrada_estoque_em": a.get("entrada_estoque_em") or "",
        "atualizado_em_pos_lote": agora,
    }


def gravar_undo_snapshot(conn, token: str, agora: str, descricao: str, snapshot_itens: list[dict]) -> None:
    """Grava o snapshot singleton na tabela lote_undo_snapshot dentro da transação ativa."""
    conn.execute(
        """
        INSERT OR REPLACE INTO lote_undo_snapshot (id, token, criado_em, descricao, payload_json)
        VALUES (1, ?, ?, ?, ?)
        """,
        (token, agora, descricao, json.dumps(snapshot_itens, ensure_ascii=False)),
    )


def aplicar_lote_estoque(conn, body) -> dict:
    resumo, afetados = _planejar_lote(conn, body)
    if not afetados:
        return {
            "undo_token": None,
            "descricao": "Nenhuma alteração aplicada.",
            "total_afetados": 0,
            "ficarao_pendentes_myp": 0,
            "mantem_sync_myp": 0,
            "desempatados": 0,
        }

    token = uuid4().hex
    agora = _agora_preciso_iso()
    descricao = _descrever_lote(body, len(afetados))
    snapshot_itens = [montar_snapshot_item(entry["antes"], agora) for entry in afetados]
    desempatados = 0

    if conn.in_transaction:
        conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        gravar_undo_snapshot(conn, token, agora, descricao, snapshot_itens)
        for entry in afetados:
            item_id = entry["antes"]["id"]
            d = entry["depois"]
            entrada_atual = entry["antes"].get("entrada_estoque_em") or ""
            if getattr(body, "entrada_estoque_em", None):
                nova_entrada = body.entrada_estoque_em
            elif int(entry["antes"]["quantidade"] or 0) == 0 and d["quantidade"] > 0:
                nova_entrada = agora
            else:
                nova_entrada = entrada_atual
            conn.execute(
                """
                UPDATE estoque_itens
                SET idioma = ?, qualidade = ?, raridade = ?, status = ?,
                    quantidade = ?, preco_venda_centavos = ?, observacao = ?,
                    precificado_auto = ?, sincronizado_myp = ?, atualizado_em = ?,
                    entrada_estoque_em = ?
                WHERE id = ?
                """,
                (
                    d["idioma"], d["qualidade"], d["raridade"], d["status"],
                    d["quantidade"], d["preco_venda_centavos"], d["observacao"],
                    d["precificado_auto"], d["sincronizado_myp"], agora, nova_entrada, item_id,
                ),
            )
        if getattr(body, "reprecificar", None) is not None:
            cat_ids = {int(entry["antes"]["catalogo_id"]) for entry in afetados if entry["antes"].get("catalogo_id")}
            desempatados = desempatar_precos_irmas(conn, cat_ids, agora)
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return {
        "undo_token": token,
        "descricao": descricao,
        "total_afetados": resumo["total_afetados"],
        "ficarao_pendentes_myp": resumo["ficarao_pendentes_myp"],
        "mantem_sync_myp": resumo["mantem_sync_myp"],
        "desempatados": desempatados,
    }


def obter_ultimo_undo(conn) -> dict | None:
    row = conn.execute(
        "SELECT token, criado_em, descricao, payload_json FROM lote_undo_snapshot WHERE id = 1"
    ).fetchone()
    if not row:
        return None
    itens = json.loads(row["payload_json"] or "[]")
    return {
        "token": row["token"],
        "criado_em": row["criado_em"],
        "descricao": row["descricao"],
        "total_itens": len(itens),
    }


def desfazer_ultimo_lote(conn, token: str, ignorar_conflitos: bool = False) -> dict:
    row = conn.execute(
        "SELECT token, payload_json FROM lote_undo_snapshot WHERE id = 1"
    ).fetchone()
    if not row or row["token"] != token:
        raise SnapshotNaoEncontradoError("Snapshot de desfazer não encontrado ou expirado.")

    itens_snap = json.loads(row["payload_json"] or "[]")
    ids = [int(it["id"]) for it in itens_snap]
    placeholders = ",".join("?" for _ in ids) if ids else "NULL"
    atuais = {}
    if ids:
        rows = conn.execute(
            f"""
            SELECT e.id, e.atualizado_em, cat.codigo, cat.nome
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            WHERE e.id IN ({placeholders})
            """,
            ids,
        ).fetchall()
        atuais = {r["id"]: dict(r) for r in rows}

    conflitos = []
    for it in itens_snap:
        atual = atuais.get(it["id"])
        if not atual or (atual["atualizado_em"] or "") != (it.get("atualizado_em_pos_lote") or ""):
            conflitos.append({
                "id": it["id"],
                "codigo": atual["codigo"] if atual else "",
                "nome": atual["nome"] if atual else "(removido)",
            })

    if conflitos and not ignorar_conflitos:
        raise ConflitoUndoError(conflitos)

    agora = _agora_preciso_iso()
    restaurados = 0
    if conn.in_transaction:
        conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        for it in itens_snap:
            if it["id"] not in atuais:
                continue
            conn.execute(
                """
                UPDATE estoque_itens
                SET idioma = ?, qualidade = ?, raridade = ?, status = ?,
                    quantidade = ?, preco_venda_centavos = ?, observacao = ?,
                    sincronizado_myp = ?, precificado_auto = ?, atualizado_em = ?,
                    entrada_estoque_em = COALESCE(?, entrada_estoque_em)
                WHERE id = ?
                """,
                (
                    it["idioma"], it["qualidade"], it["raridade"], it["status"],
                    it["quantidade"], it["preco_venda_centavos"], it["observacao"],
                    it["sincronizado_myp"], it["precificado_auto"], agora,
                    it.get("entrada_estoque_em"), it["id"],
                ),
            )
            restaurados += 1
        conn.execute("DELETE FROM lote_undo_snapshot WHERE id = 1")
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return {"restaurados": restaurados, "conflitos_ignorados": len(conflitos)}
