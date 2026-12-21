from __future__ import annotations

import json
import re
from decimal import Decimal, ROUND_HALF_UP

import database
from services import agora_iso

CHAVE_CONFIG_PRECIFICACAO = "precificacao_config_v1"

ALIASES_RARIDADE_CHAVE = {
    "qcsr": "quarter century secret rare",
    "qcr": "quarter century secret rare",
    "quarter century secret": "quarter century secret rare",
    "quarter century": "quarter century secret rare",
    "rara secreta quarto de seculo": "quarter century secret rare",
    "quarto de seculo": "quarter century secret rare",
    "scr": "secret rare",
    "secret": "secret rare",
    "secreta": "secret rare",
    "rara secreta": "secret rare",
    "psr": "prismatic secret rare",
    "prismatic secret": "prismatic secret rare",
    "secreta prismatica": "prismatic secret rare",
    "rara secreta prismatica": "prismatic secret rare",
    "pcr": "prismatic collector's rare",
    "prismatic collectors rare": "prismatic collector's rare",
    "prismatic collector rare": "prismatic collector's rare",
    "pur": "prismatic ultimate rare",
    "prismatic ultimate": "prismatic ultimate rare",
    "cr": "collector's rare",
    "collectors rare": "collector's rare",
    "collector rare": "collector's rare",
    "rara de colecionador": "collector's rare",
    "colecionador": "collector's rare",
    "ulti": "ultimate rare",
    "ult": "ultimate rare",
    "ultimate rara": "ultimate rare",
    "rara definitiva": "ultimate rare",
    "ur": "ultra rare",
    "ultra": "ultra rare",
    "ultra rara": "ultra rare",
    "sr": "super rare",
    "super": "super rare",
    "super rara": "super rare",
    "r": "rare",
    "rara": "rare",
    "c": "common",
    "comum": "common",
    "gr": "ghost rare",
    "ghost": "ghost rare",
    "ghost rara": "ghost rare",
    "rara fantasma": "ghost rare",
    "fantasma": "ghost rare",
    "starlight": "starlight rare",
    "starlight rara": "starlight rare",
    "slr": "starlight rare",
    "gold rara": "gold rare",
    "rara dourada": "gold rare",
}

CONFIG_PRECIFICACAO_PADRAO: dict = {
    "meu_apelido_myp": "",
    "taxa_myp_pct": 11.0,
    "max_queda_pct": 25.0,
    "bloquear_multi_raridade": True,
    "preservar_manuais": True,
    "raridades_premium_ygo": [
        "quarter century",
        "qcsr",
        "starlight",
        "collector",
        "ultimate",
        "ghost",
        "prismatic",
    ],
    "raridades_premium_pkm": [
        "master ball",
        "illustration rare",
        "special illustration",
        "hyper rare",
        "secret rare",
        "alt art",
        "sir",
        "sar",
    ],
    "fator_qualidade": {"NM": 1.0, "SP": 0.85, "PLAYED": 0.70},
    "fator_idioma_outros": 0.90,
    "tiers_ativos": False,
    "tiers": [
        {
            "nome": "Bulk (< R$ 2,00)",
            "ate_centavos": 200,
            "base": "auto_livro",
            "percentual": 0.0,
            "piso_centavos": 50,
            "arredondamento_centavos": 10,
            "revisao_manual": False,
        },
        {
            "nome": "Giro Médio (R$ 2,00 – R$ 25,00)",
            "ate_centavos": 2500,
            "base": "livro_p2",
            "percentual": -2.0,
            "piso_centavos": 100,
            "arredondamento_centavos": 10,
            "revisao_manual": False,
        },
        {
            "nome": "Hits (> R$ 25,00)",
            "ate_centavos": None,
            "base": "livro_mediana_top5",
            "percentual": 0.0,
            "piso_centavos": 500,
            "arredondamento_centavos": 50,
            "revisao_manual": True,
        },
    ],
}


def normalizar_raridade_chave(raridade: str) -> str:
    bruto = database.normalizar_texto(raridade or "")
    if not bruto:
        return ""
    bruto = re.sub(r"\s*,\s*(?:1st(?:\s+edition)?|unlimited|limited)\s*$", "", bruto)
    bruto = re.sub(r"\b(?:1st(?:\s+edition)?|unlimited)\b", "", bruto)
    bruto = re.sub(r",\s*$", "", bruto)
    bruto = re.sub(r"\s+", " ", bruto).strip()
    if not bruto:
        return ""
    if bruto in ALIASES_RARIDADE_CHAVE:
        return ALIASES_RARIDADE_CHAVE[bruto]
    sem_ponto = bruto.replace("'", "").replace(".", "")
    if sem_ponto in ALIASES_RARIDADE_CHAVE:
        return ALIASES_RARIDADE_CHAVE[sem_ponto]
    return bruto


def classificar_qualidade_grupo(qualidade: str) -> str:
    q = database.normalizar_texto(qualidade or "").upper()
    if not q or q in {"M", "NM", "NEAR MINT", "MINT"}:
        return "NM"
    if q in {"SP", "LP", "SLIGHTLY PLAYED", "LIGHTLY PLAYED"}:
        return "SP"
    if q in {"MP", "HP", "D", "DM", "DMG", "MODERATELY PLAYED", "HEAVILY PLAYED", "DAMAGED"}:
        return "PLAYED"
    if "NEAR" in q:
        return "NM"
    if "SLIGHT" in q:
        return "SP"
    if "PLAYED" in q or "DAMAG" in q:
        return "PLAYED"
    return "NM"


def classificar_idioma_grupo(idioma: str) -> str:
    i = database.normalizar_texto(idioma or "").upper()
    if not i:
        return "PT_EN"
    if i in {"PT", "BR", "PT-BR", "PORTUGUES", "EN", "INGLES", "ENGLISH"}:
        return "PT_EN"
    if "PORTUG" in i or "INGL" in i or "ENGL" in i:
        return "PT_EN"
    return "OUTROS"


def carregar_config_precificacao(conn) -> dict:
    cfg = json.loads(json.dumps(CONFIG_PRECIFICACAO_PADRAO))
    row = conn.execute(
        "SELECT valor_json FROM app_config WHERE chave = ?",
        (CHAVE_CONFIG_PRECIFICACAO,),
    ).fetchone()
    if not row or not row["valor_json"]:
        return cfg
    try:
        salvo = json.loads(row["valor_json"])
    except Exception:
        return cfg
    if isinstance(salvo, dict):
        for k in (
            "meu_apelido_myp",
            "taxa_myp_pct",
            "max_queda_pct",
            "bloquear_multi_raridade",
            "preservar_manuais",
            "fator_idioma_outros",
            "tiers_ativos",
        ):
            if k in salvo and salvo[k] is not None:
                cfg[k] = salvo[k]
        for k in ("raridades_premium_ygo", "raridades_premium_pkm", "tiers"):
            if isinstance(salvo.get(k), list) and salvo[k]:
                cfg[k] = salvo[k]
        if isinstance(salvo.get("fator_qualidade"), dict):
            fq = dict(cfg["fator_qualidade"])
            for qk, qv in salvo["fator_qualidade"].items():
                try:
                    fq[str(qk).upper()] = float(qv)
                except (TypeError, ValueError):
                    pass
            cfg["fator_qualidade"] = fq
    return cfg


def salvar_config_precificacao(conn, dados: dict) -> dict:
    atual = carregar_config_precificacao(conn)
    for k in (
        "meu_apelido_myp",
        "taxa_myp_pct",
        "max_queda_pct",
        "bloquear_multi_raridade",
        "preservar_manuais",
        "raridades_premium_ygo",
        "raridades_premium_pkm",
        "fator_qualidade",
        "fator_idioma_outros",
        "tiers_ativos",
        "tiers",
    ):
        if k in dados and dados[k] is not None:
            atual[k] = dados[k]
    atual["meu_apelido_myp"] = str(atual.get("meu_apelido_myp") or "").strip()
    atual["taxa_myp_pct"] = max(0.0, min(50.0, float(atual.get("taxa_myp_pct", 11.0))))
    atual["max_queda_pct"] = max(0.0, min(100.0, float(atual.get("max_queda_pct", 25.0))))
    atual["fator_idioma_outros"] = max(0.1, min(2.0, float(atual.get("fator_idioma_outros", 0.9))))
    agora = agora_iso()
    conn.execute(
        """
        INSERT OR REPLACE INTO app_config (chave, valor_json, atualizado_em)
        VALUES (?, ?, ?)
        """,
        (CHAVE_CONFIG_PRECIFICACAO, json.dumps(atual, ensure_ascii=False), agora),
    )
    return atual


def eh_raridade_premium(raridade: str, jogo: str, cfg: dict) -> bool:
    norm = normalizar_raridade_chave(raridade)
    if not norm:
        return False
    chave_lista = "raridades_premium_pkm" if (jogo or "YGO").upper() == "PKM" else "raridades_premium_ygo"
    termos = cfg.get(chave_lista) or []
    return any(database.normalizar_texto(t) in norm for t in termos if str(t).strip())


def eh_codigo_multi_raridade(raridades_possiveis: list[str], qtd_raridades_estoque: int) -> bool:
    if qtd_raridades_estoque >= 2:
        return True
    unicas = {normalizar_raridade_chave(r) for r in (raridades_possiveis or []) if normalizar_raridade_chave(r)}
    return len(unicas) >= 2


def _calcular_mediana_centavos(precos: list[int]) -> int | None:
    if not precos:
        return None
    ords = sorted(int(p) for p in precos if p and p > 0)
    if not ords:
        return None
    n = len(ords)
    meio = n // 2
    if n % 2 == 1:
        return ords[meio]
    return int(((Decimal(ords[meio - 1]) + Decimal(ords[meio])) / Decimal("2")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _multiplicar_fator_centavos(centavos: int, fator: float) -> int:
    dec = (Decimal(int(centavos)) * Decimal(str(fator))).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return max(1, int(dec))


def _resolver_catalogo_id(conn, idproduto: str, codigo: str, colecao_id_forcado: int | None) -> int | None:
    idp = (idproduto or "").strip()
    cod = (codigo or "").strip()
    if idp:
        if colecao_id_forcado:
            row = conn.execute(
                "SELECT id FROM catalogo_cartas WHERE colecao_id = ? AND idproduto = ?",
                (colecao_id_forcado, idp),
            ).fetchone()
            if row:
                return int(row["id"])
        row = conn.execute("SELECT id FROM catalogo_cartas WHERE idproduto = ? ORDER BY id DESC LIMIT 1", (idp,)).fetchone()
        if row:
            return int(row["id"])
    if cod:
        cod_norm = database.normalizar_codigo_carta(cod)
        if colecao_id_forcado:
            rows = conn.execute(
                "SELECT id, codigo FROM catalogo_cartas WHERE colecao_id = ?",
                (colecao_id_forcado,),
            ).fetchall()
            for r in rows:
                if database.normalizar_codigo_carta(r["codigo"] or "") == cod_norm:
                    return int(r["id"])
        row = conn.execute("SELECT id FROM catalogo_cartas WHERE UPPER(codigo) = UPPER(?) LIMIT 1", (cod,)).fetchone()
        if row:
            return int(row["id"])
    return None


def _metricas_ofertas(ofertas: list[dict]) -> dict:
    ords = sorted(ofertas, key=lambda x: x["preco_centavos"])
    precos = [o["preco_centavos"] for o in ords]
    qtd_ofertas = len(ords)
    qtd_unidades = sum(max(1, int(o.get("quantidade") or 1)) for o in ords)
    p1 = precos[0] if len(precos) >= 1 else None
    p2 = precos[1] if len(precos) >= 2 else None
    p3 = precos[2] if len(precos) >= 3 else None
    med3 = _calcular_mediana_centavos(precos[:3])
    med5 = _calcular_mediana_centavos(precos[:5])
    return {
        "qtd_ofertas": qtd_ofertas,
        "qtd_unidades": qtd_unidades,
        "p1_centavos": p1,
        "p2_centavos": p2,
        "p3_centavos": p3,
        "mediana_top3_centavos": med3,
        "mediana_top5_centavos": med5,
    }


def _upsert_livro_bucket(
    conn,
    catalogo_id: int,
    raridade_norm: str,
    raridade_exibicao: str,
    qualidade_grupo: str,
    idioma_grupo: str,
    ofertas: list[dict],
    agora: str,
) -> None:
    met = _metricas_ofertas(ofertas)
    ref_nova = met["p2_centavos"] or met["p1_centavos"]
    existente = conn.execute(
        """
        SELECT p2_centavos, p1_centavos, ref_anterior_centavos
        FROM catalogo_livro_ofertas
        WHERE catalogo_id = ? AND raridade_norm = ? AND qualidade_grupo = ? AND idioma_grupo = ?
        """,
        (catalogo_id, raridade_norm, qualidade_grupo, idioma_grupo),
    ).fetchone()
    ref_anterior = None
    if existente:
        ref_ant_db = existente["p2_centavos"] or existente["p1_centavos"]
        if ref_ant_db and ref_nova and int(ref_ant_db) != int(ref_nova):
            ref_anterior = int(ref_ant_db)
        else:
            ref_anterior = existente["ref_anterior_centavos"]

    conn.execute(
        """
        INSERT INTO catalogo_livro_ofertas (
            catalogo_id, raridade_norm, raridade_exibicao, qualidade_grupo, idioma_grupo,
            qtd_ofertas, qtd_unidades, p1_centavos, p2_centavos, p3_centavos,
            mediana_top3_centavos, mediana_top5_centavos, ref_anterior_centavos, atualizado_em
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(catalogo_id, raridade_norm, qualidade_grupo, idioma_grupo)
        DO UPDATE SET
            raridade_exibicao = excluded.raridade_exibicao,
            qtd_ofertas = excluded.qtd_ofertas,
            qtd_unidades = excluded.qtd_unidades,
            p1_centavos = excluded.p1_centavos,
            p2_centavos = excluded.p2_centavos,
            p3_centavos = excluded.p3_centavos,
            mediana_top3_centavos = excluded.mediana_top3_centavos,
            mediana_top5_centavos = excluded.mediana_top5_centavos,
            ref_anterior_centavos = excluded.ref_anterior_centavos,
            atualizado_em = excluded.atualizado_em
        """,
        (
            catalogo_id,
            raridade_norm,
            raridade_exibicao,
            qualidade_grupo,
            idioma_grupo,
            met["qtd_ofertas"],
            met["qtd_unidades"],
            met["p1_centavos"],
            met["p2_centavos"],
            met["p3_centavos"],
            met["mediana_top3_centavos"],
            met["mediana_top5_centavos"],
            ref_anterior,
            agora,
        ),
    )


def importar_livro_ofertas_registros(
    conn,
    registros: list[dict],
    colecao_id_forcado: int | None = None,
    meu_apelido_override: str = "",
) -> dict:
    cfg = carregar_config_precificacao(conn)
    meu_apelido = database.normalizar_texto(meu_apelido_override or cfg.get("meu_apelido_myp") or "")
    agora = agora_iso()

    grupos_exatos: dict[tuple[int, str, str, str], list[dict]] = {}
    grupos_qual: dict[tuple[int, str, str], list[dict]] = {}
    grupos_rar: dict[tuple[int, str], list[dict]] = {}
    rar_exib: dict[tuple[int, str], str] = {}

    ofertas_validas = 0
    ofertas_ignoradas_proprias = 0
    sem_catalogo = 0

    for reg in registros:
        vendedor_norm = database.normalizar_texto(str(reg.get("vendedor") or ""))
        if meu_apelido and vendedor_norm and vendedor_norm == meu_apelido:
            ofertas_ignoradas_proprias += 1
            continue

        preco = reg.get("preco_centavos")
        if preco is None:
            preco = database.parse_centavos(reg.get("preco"))
        if not preco or int(preco) <= 0:
            continue
        preco_int = int(preco)

        cat_id = _resolver_catalogo_id(
            conn,
            str(reg.get("idproduto") or ""),
            str(reg.get("codigo") or ""),
            colecao_id_forcado,
        )
        if not cat_id:
            sem_catalogo += 1
            continue

        rar_raw = str(reg.get("raridade") or "").strip()
        rar_norm = normalizar_raridade_chave(rar_raw)
        qual_grp = classificar_qualidade_grupo(str(reg.get("qualidade") or ""))
        idi_grp = classificar_idioma_grupo(str(reg.get("idioma") or ""))
        qtd = max(1, database.parse_int(reg.get("quantidade"), 1))

        oferta = {"preco_centavos": preco_int, "quantidade": qtd}
        grupos_exatos.setdefault((cat_id, rar_norm, qual_grp, idi_grp), []).append(oferta)
        grupos_qual.setdefault((cat_id, rar_norm, qual_grp), []).append(oferta)
        grupos_rar.setdefault((cat_id, rar_norm), []).append(oferta)
        if (cat_id, rar_norm) not in rar_exib or not rar_exib[(cat_id, rar_norm)]:
            rar_exib[(cat_id, rar_norm)] = rar_raw
        ofertas_validas += 1

    buckets_atualizados = 0
    cartas_ids: set[int] = set()
    for (cat_id, rar_norm, qual_grp, idi_grp), lista in grupos_exatos.items():
        _upsert_livro_bucket(conn, cat_id, rar_norm, rar_exib.get((cat_id, rar_norm), ""), qual_grp, idi_grp, lista, agora)
        buckets_atualizados += 1
        cartas_ids.add(cat_id)
    for (cat_id, rar_norm, qual_grp), lista in grupos_qual.items():
        _upsert_livro_bucket(conn, cat_id, rar_norm, rar_exib.get((cat_id, rar_norm), ""), qual_grp, "TODOS", lista, agora)
        buckets_atualizados += 1
    for (cat_id, rar_norm), lista in grupos_rar.items():
        _upsert_livro_bucket(conn, cat_id, rar_norm, rar_exib.get((cat_id, rar_norm), ""), "TODOS", "TODOS", lista, agora)
        buckets_atualizados += 1

    return {
        "tipo": "LIVRO_OFERTAS",
        "colecao_id": colecao_id_forcado,
        "cartas_atualizadas": len(cartas_ids),
        "buckets_atualizados": buckets_atualizados,
        "ofertas_validas": ofertas_validas,
        "ofertas_ignoradas_proprias": ofertas_ignoradas_proprias,
        "sem_catalogo": sem_catalogo,
        "mensagem": (
            f"Livro importado: {len(cartas_ids)} carta(s), {ofertas_validas} oferta(s) válida(s)"
            + (f", {ofertas_ignoradas_proprias} própria(s) ignorada(s)" if ofertas_ignoradas_proprias else "")
            + (f", {sem_catalogo} sem match no catálogo" if sem_catalogo else "")
            + "."
        ),
    }


def carregar_mapa_livro(conn, catalogo_ids: list[int]) -> dict[int, list[dict]]:
    ids = sorted({int(i) for i in catalogo_ids if i is not None})
    if not ids:
        return {}
    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(
        f"""
        SELECT * FROM catalogo_livro_ofertas
        WHERE catalogo_id IN ({placeholders})
        """,
        ids,
    ).fetchall()
    mapa: dict[int, list[dict]] = {}
    for r in rows:
        mapa.setdefault(int(r["catalogo_id"]), []).append(dict(r))
    return mapa


def _extrair_valor_bucket(bucket: dict, base: str) -> tuple[int | None, str]:
    if base == "livro_p1":
        return bucket.get("p1_centavos"), "Livro P1"
    if base == "livro_mediana_top3":
        return bucket.get("mediana_top3_centavos") or bucket.get("p2_centavos") or bucket.get("p1_centavos"), "Livro Med3"
    if base == "livro_mediana_top5":
        return bucket.get("mediana_top5_centavos") or bucket.get("mediana_top3_centavos") or bucket.get("p1_centavos"), "Livro Med5"
    # livro_p2 ou auto_livro
    if bucket.get("p2_centavos"):
        return bucket.get("p2_centavos"), "Livro P2"
    return bucket.get("p1_centavos"), "Livro P1"


def _buscar_bucket(rows: list[dict], rar_norm: str, qual: str, idi: str) -> dict | None:
    for b in rows:
        if (b.get("raridade_norm") or "") == rar_norm and b.get("qualidade_grupo") == qual and b.get("idioma_grupo") == idi:
            return b
    return None


def resolver_referencia_item(
    livro_rows: list[dict],
    item: dict,
    base: str,
    cfg: dict,
    ignorar_multi_raridade: bool = True,
    ignorar_raridade_premium: bool = False,
) -> dict:
    rar_norm = normalizar_raridade_chave(item.get("raridade") or "")
    qual_grp = classificar_qualidade_grupo(item.get("qualidade") or "")
    idi_grp = classificar_idioma_grupo(item.get("idioma") or "")
    rar_poss = item.get("raridades_possiveis") or []
    qtd_rar_est = int(item.get("qtd_raridades_estoque") or 0)
    eh_multi = eh_codigo_multi_raridade(rar_poss, qtd_rar_est)
    eh_prem = eh_raridade_premium(item.get("raridade") or "", item.get("colecao_jogo") or "YGO", cfg)

    # Tenta encontrar bucket no livro se base usar livro
    usa_livro = base == "auto_livro" or base.startswith("livro_")
    bucket = None
    fator = 1.0
    label_extra = ""

    if usa_livro and livro_rows:
        # 1) Exato (raridade, qualidade, idioma)
        bucket = _buscar_bucket(livro_rows, rar_norm, qual_grp, idi_grp)
        # 2) Qualquer idioma (raridade, qualidade, TODOS)
        if not bucket:
            bucket = _buscar_bucket(livro_rows, rar_norm, qual_grp, "TODOS")
            if bucket and idi_grp == "OUTROS":
                fator *= float(cfg.get("fator_idioma_outros", 0.90))
                label_extra = " (Idioma)"
        # 3) Fallback NM com fator de qualidade se item for SP/PLAYED
        if not bucket and qual_grp != "NM":
            bucket = _buscar_bucket(livro_rows, rar_norm, "NM", idi_grp) or _buscar_bucket(livro_rows, rar_norm, "NM", "TODOS")
            if bucket:
                fq = cfg.get("fator_qualidade") or {}
                fator *= float(fq.get(qual_grp, 0.85 if qual_grp == "SP" else 0.70))
                label_extra = f" ({qual_grp} est.)"
        # 4) Fallback raridade geral (TODOS/TODOS)
        if not bucket:
            bucket = _buscar_bucket(livro_rows, rar_norm, "TODOS", "TODOS")
            if bucket:
                label_extra = " (Geral)"
        # 5) Se raridade não veio preenchida no estoque ou livro sem raridade
        if not bucket and not rar_norm:
            bucket = _buscar_bucket(livro_rows, "", qual_grp, idi_grp) or _buscar_bucket(livro_rows, "", "TODOS", "TODOS")

    if bucket:
        ref_bruto, label_base = _extrair_valor_bucket(bucket, base)
        if ref_bruto and ref_bruto > 0:
            ref_final = _multiplicar_fator_centavos(ref_bruto, fator) if fator != 1.0 else int(ref_bruto)
            qtd_of = int(bucket.get("qtd_ofertas") or 0)
            ref_ant = bucket.get("ref_anterior_centavos")
            spike_pct = None
            if ref_ant and int(ref_ant) > 0:
                ref_cmp = int(bucket.get("p2_centavos") or bucket.get("p1_centavos") or ref_bruto)
                spike_pct = float(
                    ((Decimal(ref_cmp - int(ref_ant)) * Decimal("100")) / Decimal(int(ref_ant))).quantize(
                        Decimal("0.1"), rounding=ROUND_HALF_UP
                    )
                )
            return {
                "ref_centavos": ref_final,
                "fonte_ref": "LIVRO",
                "fonte_label": f"{label_base} {qual_grp}{label_extra}".strip(),
                "bloqueio": None,
                "eh_multi_raridade": eh_multi,
                "eh_premium": eh_prem,
                "qtd_ofertas_livro": qtd_of,
                "baixa_liquidez": qtd_of <= 2,
                "spike_pct": spike_pct,
            }

    if base.startswith("livro_"):
        return {
            "ref_centavos": None,
            "fonte_ref": "NONE",
            "fonte_label": "Sem livro",
            "bloqueio": "SEM_LIVRO",
            "eh_multi_raridade": eh_multi,
            "eh_premium": eh_prem,
            "qtd_ofertas_livro": None,
            "baixa_liquidez": False,
            "spike_pct": None,
        }

    if ignorar_multi_raridade and eh_multi:
        return {
            "ref_centavos": None,
            "fonte_ref": "BLOQUEADO",
            "fonte_label": "Multi-raridade s/ livro",
            "bloqueio": "BLOQUEADO_MULTI_RARIDADE",
            "eh_multi_raridade": eh_multi,
            "eh_premium": eh_prem,
            "qtd_ofertas_livro": None,
            "baixa_liquidez": False,
            "spike_pct": None,
        }

    if ignorar_raridade_premium and eh_prem:
        return {
            "ref_centavos": None,
            "fonte_ref": "BLOQUEADO",
            "fonte_label": "Raridade premium s/ livro",
            "bloqueio": "BLOQUEADO_RARIDADE_PREMIUM",
            "eh_multi_raridade": eh_multi,
            "eh_premium": eh_prem,
            "qtd_ofertas_livro": None,
            "baixa_liquidez": False,
            "spike_pct": None,
        }

    col_ref = "med_preco_centavos" if base == "med" else "min_preco_centavos"
    ref_cat = item.get(col_ref)
    if not ref_cat or int(ref_cat) <= 0:
        return {
            "ref_centavos": None,
            "fonte_ref": "NONE",
            "fonte_label": "Sem cotação",
            "bloqueio": "SEM_REFERENCIA",
            "eh_multi_raridade": eh_multi,
            "eh_premium": eh_prem,
            "qtd_ofertas_livro": None,
            "baixa_liquidez": False,
            "spike_pct": None,
        }

    return {
        "ref_centavos": int(ref_cat),
        "fonte_ref": "CATALOGO",
        "fonte_label": "Catálogo Méd" if base == "med" else "Catálogo Mín",
        "bloqueio": None,
        "eh_multi_raridade": eh_multi,
        "eh_premium": eh_prem,
        "qtd_ofertas_livro": None,
        "baixa_liquidez": False,
        "spike_pct": None,
    }


def gerar_fila_cotacao_colecao(
    conn,
    colecao_id: int,
    modo: str = "inteligente",
    min_preco_centavos: int = 200,
) -> dict:
    col = conn.execute(
        "SELECT id, nome_slug, nome_exibicao, COALESCE(NULLIF(jogo, ''), 'YGO') AS jogo FROM colecoes WHERE id = ?",
        (colecao_id,),
    ).fetchone()
    if not col:
        return {"colecao_id": colecao_id, "colecao_slug": "", "jogo": "YGO", "itens": []}

    rows = conn.execute(
        """
        SELECT
            cat.id AS catalogo_id,
            cat.idproduto,
            cat.codigo,
            cat.nome,
            cat.min_preco_centavos,
            cat.raridades_possiveis_json,
            COUNT(DISTINCT CASE WHEN e.quantidade > 0 THEN LOWER(TRIM(COALESCE(e.raridade, ''))) END) AS qtd_rar_est,
            SUM(CASE WHEN e.quantidade > 0 THEN e.quantidade ELSE 0 END) AS qtd_total,
            MAX(CASE WHEN e.quantidade > 0 THEN COALESCE(e.preco_venda_centavos, 0) ELSE 0 END) AS max_preco_local
        FROM catalogo_cartas cat
        JOIN estoque_itens e ON e.catalogo_id = cat.id
        WHERE cat.colecao_id = ? AND e.quantidade > 0
        GROUP BY cat.id
        ORDER BY max_preco_local DESC, cat.min_preco_centavos DESC, cat.codigo ASC
        """,
        (colecao_id,),
    ).fetchall()

    rar_rows = conn.execute(
        """
        SELECT DISTINCT e.catalogo_id, e.raridade
        FROM estoque_itens e
        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
        WHERE cat.colecao_id = ? AND e.quantidade > 0 AND TRIM(COALESCE(e.raridade, '')) != ''
        """,
        (colecao_id,),
    ).fetchall()
    rar_alvo_map: dict[int, set[str]] = {}
    for rr in rar_rows:
        chave = normalizar_raridade_chave(rr["raridade"] or "")
        if chave:
            rar_alvo_map.setdefault(int(rr["catalogo_id"]), set()).add(chave)

    jogo = col["jogo"] or "YGO"
    prefixo = "pokemon" if jogo == "PKM" else "yugioh"
    cfg = carregar_config_precificacao(conn)

    itens = []
    for r in rows:
        rar_poss = json.loads(r["raridades_possiveis_json"] or "[]")
        eh_multi = eh_codigo_multi_raridade(rar_poss, int(r["qtd_rar_est"] or 0))
        preco_ref = max(int(r["max_preco_local"] or 0), int(r["min_preco_centavos"] or 0))

        if modo == "multi_raridade" and not eh_multi:
            continue
        if modo == "inteligente" and not eh_multi and preco_ref < int(min_preco_centavos):
            continue

        idp = str(r["idproduto"] or "").strip()
        if not idp:
            continue
        cid = int(r["catalogo_id"])
        itens.append({
            "catalogo_id": cid,
            "idproduto": idp,
            "codigo": r["codigo"] or "",
            "nome": r["nome"] or "",
            "jogo": jogo,
            "url": f"https://mypcards.com/{prefixo}/produto/{idp}",
            "multi_raridade": eh_multi,
            "qtd_estoque": int(r["qtd_total"] or 0),
            "raridades_alvo": sorted(rar_alvo_map.get(cid, set())),
        })

    return {
        "schema": "controle_ygo_fila_cotacao_v1",
        "colecao_id": int(col["id"]),
        "colecao_slug": col["nome_slug"],
        "colecao_nome": col["nome_exibicao"],
        "jogo": jogo,
        "meu_apelido_myp": cfg.get("meu_apelido_myp") or "",
        "total": len(itens),
        "itens": itens,
    }
