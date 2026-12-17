from copy import deepcopy
import json
import re
from uuid import uuid4

import database
from services.lote_estoque import (
    _agora_preciso_iso,
    _carregar_itens_lote,
    gravar_undo_snapshot,
    montar_snapshot_item,
)

CHAVE_REGRAS_PASTAS = "regras_pastas_v1"
CHAVE_REGRAS_PASTAS_PKM = "regras_pastas_pkm_v1"

REGRAS_PASTAS_PADRAO: list[dict] = [
    {
        "id": "foil",
        "nome": "Raridade Premium Foil",
        "ativa": True,
        "raridades_termos": [
            "Quarter Century",
            "Collector's Rare",
            "Starlight",
            "Ghost",
            "Ultimate",
            "Platinum Secret",
            "Prismatic",
        ],
        "destino": "FOIL",
    },
    {
        "id": "alto_valor",
        "nome": "Alto Valor",
        "ativa": True,
        "preco_min_centavos": 2000,
        "destino": "P1",
    },
    {
        "id": "bulk",
        "nome": "Bulk",
        "ativa": True,
        "preco_min_centavos": 1,
        "preco_max_centavos": 200,
        "destino": "BLK",
    },
    {
        "id": "colecao",
        "nome": "Caixa por Coleção",
        "ativa": True,
        "destino": "CX-{SET}",
    },
]

REGRAS_PASTAS_PADRAO_PKM: list[dict] = [
    {
        "id": "foil",
        "nome": "Versão Foil / Especial PKM",
        "ativa": True,
        "raridades_termos": [
            "Foil",
            "Reverse Foil",
            "Full-Art",
            "Altered Art",
            "Pokeball Foil",
            "Masterball Foil",
            "Promo",
            "Staff",
            "Unlimited Foil",
            "Dusk Ball",
            "Friend Ball",
            "Love Ball",
            "Poke Ball",
            "Quick Ball",
            "Team Rocket",
            "Energy Symbol",
            "Oversize",
        ],
        "destino": "PKM-FOIL",
    },
    {
        "id": "alto_valor",
        "nome": "Alto Valor PKM",
        "ativa": True,
        "preco_min_centavos": 2000,
        "destino": "PKM-P1",
    },
    {
        "id": "bulk",
        "nome": "Bulk PKM",
        "ativa": True,
        "preco_min_centavos": 1,
        "preco_max_centavos": 200,
        "destino": "PKM-BLK",
    },
    {
        "id": "colecao",
        "nome": "Caixa por Coleção PKM",
        "ativa": True,
        "destino": "PKM-CX-{SET}",
    },
]


def _chave_regras_jogo(jogo: str | None) -> str:
    return CHAVE_REGRAS_PASTAS_PKM if database.normalizar_jogo(jogo) == "PKM" else CHAVE_REGRAS_PASTAS


def obter_regras_padrao(jogo: str = "YGO") -> list[dict]:
    """Retorna cópia isolada das 4 regras padrão do classificador de pastas por jogo."""
    base = REGRAS_PASTAS_PADRAO_PKM if database.normalizar_jogo(jogo) == "PKM" else REGRAS_PASTAS_PADRAO
    return deepcopy(base)


def extrair_sigla_set(codigo: str) -> str:
    """Extrai a sigla do set em maiúsculas (ex.: yugioh_wisu-en001 -> WISU, pokemon_pbl_001/084 -> PBL)."""
    texto = (codigo or "").strip()
    if not texto:
        return "GERAL"
    if re.match(r"^pokemon_", texto, flags=re.IGNORECASE):
        sem_prefixo = re.sub(r"^pokemon_", "", texto, flags=re.IGNORECASE)
        sigla = re.split(r"[_-]", sem_prefixo, maxsplit=1)[0].strip().upper()
        return sigla or "GERAL"
    sem_prefixo = re.sub(r"^yugioh_", "", texto, flags=re.IGNORECASE)
    if "-" not in sem_prefixo:
        return "GERAL"
    sigla = sem_prefixo.split("-", 1)[0].strip().upper()
    return sigla or "GERAL"


def _normalizar_regra(regra) -> dict:
    raw = regra.model_dump() if hasattr(regra, "model_dump") else dict(regra)
    regra_id = str(raw.get("id") or "").strip()
    nome = str(raw.get("nome") or "").strip()
    destino = str(raw.get("destino") or "").strip()
    if not regra_id or not nome or not destino:
        raise ValueError("Cada regra precisa de id, nome e destino válidos.")

    normalizada = {
        "id": regra_id,
        "nome": nome,
        "ativa": bool(raw.get("ativa", True)),
        "destino": destino,
    }
    if raw.get("raridades_termos") is not None:
        termos = [str(t).strip() for t in raw["raridades_termos"] if str(t).strip()]
        normalizada["raridades_termos"] = termos
    if raw.get("preco_min_centavos") is not None:
        normalizada["preco_min_centavos"] = int(raw["preco_min_centavos"])
    if raw.get("preco_max_centavos") is not None:
        normalizada["preco_max_centavos"] = int(raw["preco_max_centavos"])
    return normalizada


def carregar_regras_pastas(conn, jogo: str = "YGO") -> list[dict]:
    """Carrega regras de app_config para o jogo informado ou retorna o padrão."""
    chave = _chave_regras_jogo(jogo)
    row = conn.execute(
        "SELECT valor_json FROM app_config WHERE chave = ?",
        (chave,),
    ).fetchone()
    if not row:
        return obter_regras_padrao(jogo)
    try:
        dados = json.loads(row["valor_json"] or "[]")
        if isinstance(dados, list) and dados:
            return [_normalizar_regra(r) for r in dados]
    except (ValueError, TypeError):
        pass
    return obter_regras_padrao(jogo)


def salvar_regras_pastas(conn, regras: list, jogo: str = "YGO") -> list[dict]:
    """Valida e persiste as regras customizadas em app_config para o jogo informado."""
    if not regras:
        raise ValueError("Informe ao menos uma regra.")
    normalizadas = [_normalizar_regra(r) for r in regras]
    agora = _agora_preciso_iso()
    chave = _chave_regras_jogo(jogo)
    conn.execute(
        """
        INSERT OR REPLACE INTO app_config (chave, valor_json, atualizado_em)
        VALUES (?, ?, ?)
        """,
        (chave, json.dumps(normalizadas, ensure_ascii=False), agora),
    )
    conn.commit()
    return normalizadas


def _regra_casa_item(regra: dict, item: dict) -> bool:
    if not regra.get("ativa", True):
        return False

    regra_id = regra.get("id")
    raridade_lower = (item["raridade"] or "").lower()
    preco = item["preco_venda_centavos"]

    if regra_id == "foil" or regra.get("raridades_termos") is not None:
        termos = regra.get("raridades_termos") or []
        return any(t.lower() in raridade_lower for t in termos if t)

    preco_min = regra.get("preco_min_centavos")
    preco_max = regra.get("preco_max_centavos")
    if preco_min is not None or preco_max is not None:
        if preco is None:
            return False
        preco_int = int(preco)
        if preco_min is not None and preco_int < int(preco_min):
            return False
        if preco_max is not None and preco_int > int(preco_max):
            return False
        return True

    return True


def _avaliar_item_regras(regras: list[dict], item: dict) -> tuple[dict, str] | tuple[None, None]:
    for regra in regras:
        if _regra_casa_item(regra, item):
            sigla = extrair_sigla_set(item["codigo"])
            destino = regra["destino"].replace("{SET}", sigla).strip()
            return regra, destino
    return None, None


def simular_classificacao_pastas(
    conn,
    colecao_id: int | None = None,
    apenas_sem_pasta: bool = True,
    apenas_em_estoque: bool = True,
    jogo: str | None = None,
) -> dict:
    """Simula a classificação de pastas em modo First-Match-Wins sem alterar o banco."""
    regras_ygo = carregar_regras_pastas(conn, "YGO")
    regras_pkm = carregar_regras_pastas(conn, "PKM")
    condicoes = ["1=1"]
    params: list = []
    if colecao_id is not None:
        condicoes.append("cat.colecao_id = ?")
        params.append(int(colecao_id))
    jogo_norm = database.normalizar_jogo(jogo)
    if jogo_norm:
        condicoes.append("c.jogo = ?")
        params.append(jogo_norm)
    if apenas_em_estoque:
        condicoes.append("e.quantidade > 0")
    if apenas_sem_pasta:
        condicoes.append("TRIM(COALESCE(e.observacao, '')) = ''")

    rows = conn.execute(
        f"""
        SELECT
            e.id AS estoque_item_id,
            cat.codigo,
            cat.nome,
            e.raridade,
            e.preco_venda_centavos,
            e.observacao,
            COALESCE(NULLIF(c.jogo, ''), 'YGO') AS colecao_jogo
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        JOIN colecoes c ON c.id = cat.colecao_id
        WHERE {' AND '.join(condicoes)}
        ORDER BY cat.codigo ASC, e.id ASC
        """,
        params,
    ).fetchall()

    regras_ordem = regras_pkm if jogo_norm == "PKM" else (regras_ygo if jogo_norm == "YGO" else regras_ygo + regras_pkm)
    ordem_regras = {r["id"]: idx for idx, r in enumerate(regras_ordem)}
    grupos_map: dict[tuple[str, str], dict] = {}
    sugestoes: list[dict] = []

    for row in rows:
        item = dict(row)
        regras_item = regras_pkm if item.get("colecao_jogo") == "PKM" else regras_ygo
        regra, destino = _avaliar_item_regras(regras_item, item)
        if not regra or not destino:
            continue
        obs_atual = (item["observacao"] or "").strip()
        if obs_atual == destino:
            continue

        sugestoes.append({
            "estoque_item_id": item["estoque_item_id"],
            "codigo": item["codigo"],
            "nome": item["nome"],
            "raridade": item["raridade"] or "",
            "preco_venda_centavos": item["preco_venda_centavos"],
            "observacao_atual": item["observacao"] or "",
            "pasta_sugerida": destino,
            "regra_id": regra["id"],
            "regra_nome": regra["nome"],
        })

        chave_grupo = (regra["id"], destino)
        if chave_grupo not in grupos_map:
            grupos_map[chave_grupo] = {
                "regra_id": regra["id"],
                "regra_nome": regra["nome"],
                "pasta_sugerida": destino,
                "total": 0,
            }
        grupos_map[chave_grupo]["total"] += 1

    grupos = sorted(
        grupos_map.values(),
        key=lambda g: (ordem_regras.get(g["regra_id"], 999), g["pasta_sugerida"]),
    )

    return {
        "total_analisados": len(rows),
        "total_sugestoes": len(sugestoes),
        "ficarao_pendentes_myp": 0,
        "grupos": grupos,
        "sugestoes": sugestoes,
    }


def aplicar_classificacao_pastas(conn, itens: list) -> dict:
    """Aplica pastas aprovadas em transação BEGIN IMMEDIATE com snapshot Undo e sync MYP intacto."""
    pasta_por_id: dict[int, str] = {}
    for entry in itens:
        raw = entry.model_dump() if hasattr(entry, "model_dump") else dict(entry)
        item_id = int(raw["estoque_item_id"])
        pasta = str(raw["pasta"] or "").strip()
        if pasta:
            pasta_por_id[item_id] = pasta

    registros = _carregar_itens_lote(conn, list(pasta_por_id.keys()))
    mudancas = []
    for reg in registros:
        nova_pasta = pasta_por_id[reg["id"]]
        if (reg["observacao"] or "") != nova_pasta:
            mudancas.append((reg, nova_pasta))

    if not mudancas:
        return {
            "undo_token": None,
            "descricao": "Nenhuma alteração aplicada.",
            "total_afetados": 0,
            "ficarao_pendentes_myp": 0,
            "mantem_sync_myp": 0,
        }

    token = uuid4().hex
    agora = _agora_preciso_iso()
    descricao = f"Auto-classificação de pastas em {len(mudancas)} item(ns)"
    snapshot_itens = [montar_snapshot_item(reg, agora) for reg, _ in mudancas]

    if conn.in_transaction:
        conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        gravar_undo_snapshot(conn, token, agora, descricao, snapshot_itens)
        for reg, nova_pasta in mudancas:
            conn.execute(
                "UPDATE estoque_itens SET observacao = ?, atualizado_em = ? WHERE id = ?",
                (nova_pasta, agora, reg["id"]),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return {
        "undo_token": token,
        "descricao": descricao,
        "total_afetados": len(mudancas),
        "ficarao_pendentes_myp": 0,
        "mantem_sync_myp": len(mudancas),
    }
