import hmac
import json
import secrets

import database
from services import agora_iso, backup

BRIDGE_CONFIG_KEY = "bridge_config_v1"
VERSAO_PONTE = "2.1.0"


class BridgeDisabledError(Exception):
    """Ponte direta está desativada nas configurações."""


class BridgeAuthError(Exception):
    """Token da ponte ausente ou inválido."""


def _salvar_config_bridge(conn, cfg: dict) -> dict:
    agora = agora_iso()
    limpo = {
        "ativo": bool(cfg.get("ativo", True)),
        "backup_antes_mutacao": bool(cfg.get("backup_antes_mutacao", True)),
        "token": str(cfg.get("token") or "").strip() or secrets.token_urlsafe(24),
    }
    conn.execute(
        """
        INSERT INTO app_config (chave, valor_json, atualizado_em)
        VALUES (?, ?, ?)
        ON CONFLICT(chave) DO UPDATE SET
            valor_json = excluded.valor_json,
            atualizado_em = excluded.atualizado_em
        """,
        (BRIDGE_CONFIG_KEY, json.dumps(limpo, ensure_ascii=False), agora),
    )
    return limpo


def obter_ou_criar_config_bridge(conn) -> dict:
    row = conn.execute("SELECT valor_json FROM app_config WHERE chave = ?", (BRIDGE_CONFIG_KEY,)).fetchone()
    if row:
        try:
            raw = json.loads(row["valor_json"] or "{}")
        except json.JSONDecodeError:
            raw = {}
        token = str(raw.get("token") or "").strip()
        if token:
            return {
                "ativo": bool(raw.get("ativo", True)),
                "backup_antes_mutacao": bool(raw.get("backup_antes_mutacao", True)),
                "token": token,
            }
    return _salvar_config_bridge(
        conn,
        {
            "ativo": True,
            "backup_antes_mutacao": True,
            "token": secrets.token_urlsafe(24),
        },
    )


def mascarar_config_bridge(cfg: dict, revelar_token: bool = False) -> dict:
    tok = str(cfg.get("token") or "")
    if len(tok) >= 10:
        preview = f"{tok[:4]}...{tok[-4:]}"
    elif tok:
        preview = "****"
    else:
        preview = ""
    out = {
        "ativo": bool(cfg.get("ativo", True)),
        "backup_antes_mutacao": bool(cfg.get("backup_antes_mutacao", True)),
        "token_configurado": bool(tok),
        "token_preview": preview,
    }
    if revelar_token:
        out["token"] = tok
    return out


def atualizar_config_bridge(conn, dados: dict) -> dict:
    atual = obter_ou_criar_config_bridge(conn)
    if "ativo" in dados and dados["ativo"] is not None:
        atual["ativo"] = bool(dados["ativo"])
    if "backup_antes_mutacao" in dados and dados["backup_antes_mutacao"] is not None:
        atual["backup_antes_mutacao"] = bool(dados["backup_antes_mutacao"])
    return _salvar_config_bridge(conn, atual)


def rotacionar_token_bridge(conn) -> dict:
    atual = obter_ou_criar_config_bridge(conn)
    atual["token"] = secrets.token_urlsafe(24)
    return _salvar_config_bridge(conn, atual)


def validar_token_bridge(conn, header_token: str | None) -> dict:
    cfg = obter_ou_criar_config_bridge(conn)
    if not cfg.get("ativo", True):
        raise BridgeDisabledError("Ponte direta pausada nas configurações do Controle YGO.")
    informado = str(header_token or "").strip()
    if not informado or not hmac.compare_digest(informado, cfg["token"]):
        raise BridgeAuthError("Token da ponte ausente ou inválido.")
    return cfg


def garantir_backup_se_ativo(conn, motivo: str) -> dict | None:
    cfg = obter_ou_criar_config_bridge(conn)
    if not cfg.get("backup_antes_mutacao", True):
        return None
    return backup.criar_backup_pre_mutacao(motivo=motivo)


def criar_ou_atualizar_inbox(
    conn,
    tipo: str,
    titulo: str,
    payload: dict,
    resumo: dict | None = None,
    colecao_id: int | None = None,
    referencia_externa: str = "",
    substituir_pendente_mesma_colecao: bool = False,
    substituir_pendente_mesma_ref: bool = False,
) -> int:
    agora = agora_iso()
    resumo_json = json.dumps(resumo or {}, ensure_ascii=False)
    payload_json = json.dumps(payload, ensure_ascii=False)
    ref = str(referencia_externa or "").strip()

    if substituir_pendente_mesma_colecao and colecao_id is not None:
        conn.execute(
            """
            UPDATE bridge_inbox
            SET status = 'DESCARTADO'
            WHERE tipo = ? AND colecao_id = ? AND status = 'PENDENTE'
            """,
            (tipo, int(colecao_id)),
        )

    if substituir_pendente_mesma_ref and ref:
        existente = conn.execute(
            """
            SELECT id FROM bridge_inbox
            WHERE tipo = ? AND referencia_externa = ? AND status = 'PENDENTE'
            ORDER BY id DESC LIMIT 1
            """,
            (tipo, ref),
        ).fetchone()
        if existente:
            conn.execute(
                """
                UPDATE bridge_inbox
                SET titulo = ?, colecao_id = ?, resumo_json = ?, payload_json = ?, criado_em = ?
                WHERE id = ?
                """,
                (titulo, colecao_id, resumo_json, payload_json, agora, int(existente["id"])),
            )
            return int(existente["id"])

    cur = conn.execute(
        """
        INSERT INTO bridge_inbox
            (tipo, colecao_id, referencia_externa, titulo, resumo_json, payload_json, status, criado_em)
        VALUES (?, ?, ?, ?, ?, ?, 'PENDENTE', ?)
        """,
        (tipo, colecao_id, ref, titulo, resumo_json, payload_json, agora),
    )
    return int(cur.lastrowid)


def contar_inbox_pendentes_por_tipo(conn) -> dict:
    rows = conn.execute(
        """
        SELECT tipo, COUNT(*) AS qtd
        FROM bridge_inbox
        WHERE status = 'PENDENTE'
        GROUP BY tipo
        """
    ).fetchall()
    por_tipo = {r["tipo"]: int(r["qtd"]) for r in rows}
    return {"total": sum(por_tipo.values()), "por_tipo": por_tipo}


def listar_inbox(conn, status: str = "PENDENTE", tipo: str = "") -> list[dict]:
    filtros: list[str] = []
    params: list = []
    if status and status.upper() != "TODOS":
        filtros.append("b.status = ?")
        params.append(status.upper())
    if tipo:
        filtros.append("b.tipo = ?")
        params.append(tipo.upper())
    where_sql = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    rows = conn.execute(
        f"""
        SELECT
            b.id, b.tipo, b.colecao_id, b.referencia_externa, b.titulo,
            b.resumo_json, b.status, b.criado_em,
            c.nome_slug AS colecao_slug,
            c.nome_exibicao AS colecao_nome
        FROM bridge_inbox b
        LEFT JOIN colecoes c ON c.id = b.colecao_id
        {where_sql}
        ORDER BY b.id DESC
        LIMIT 100
        """,
        params,
    ).fetchall()
    out: list[dict] = []
    for r in rows:
        d = dict(r)
        try:
            d["resumo"] = json.loads(d.pop("resumo_json", "{}") or "{}")
        except json.JSONDecodeError:
            d["resumo"] = {}
        out.append(d)
    return out


def obter_inbox_detalhe(conn, inbox_id: int) -> dict | None:
    row = conn.execute(
        """
        SELECT
            b.*,
            c.nome_slug AS colecao_slug,
            c.nome_exibicao AS colecao_nome
        FROM bridge_inbox b
        LEFT JOIN colecoes c ON c.id = b.colecao_id
        WHERE b.id = ?
        """,
        (inbox_id,),
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["resumo"] = json.loads(d.pop("resumo_json", "{}") or "{}")
    except json.JSONDecodeError:
        d["resumo"] = {}
    try:
        d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
    except json.JSONDecodeError:
        d["payload"] = {}
    return d


def atualizar_inbox_status(conn, inbox_id: int, status: str, colecao_id: int | None = None) -> dict | None:
    atual = conn.execute("SELECT id FROM bridge_inbox WHERE id = ?", (inbox_id,)).fetchone()
    if not atual:
        return None
    if colecao_id is not None:
        conn.execute(
            "UPDATE bridge_inbox SET status = ?, colecao_id = ? WHERE id = ?",
            (status, int(colecao_id), inbox_id),
        )
    else:
        conn.execute("UPDATE bridge_inbox SET status = ? WHERE id = ?", (status, inbox_id))
    return obter_inbox_detalhe(conn, inbox_id)


def _decodificar_job(row) -> dict | None:
    if not row:
        return None
    d = dict(row)
    try:
        d["itens"] = json.loads(d.pop("itens_json", "[]") or "[]")
    except json.JSONDecodeError:
        d["itens"] = []
    try:
        d["resultados"] = json.loads(d.pop("resultados_json", "[]") or "[]")
    except json.JSONDecodeError:
        d["resultados"] = []
    return d


def criar_job(conn, tipo: str, modo: str, itens: list[dict]) -> dict:
    agora = agora_iso()
    conn.execute(
        """
        UPDATE bridge_jobs
        SET status = 'ABORTADO', atualizado_em = ?
        WHERE status IN ('ATIVO', 'PAUSADO')
        """,
        (agora,),
    )
    cur = conn.execute(
        """
        INSERT INTO bridge_jobs
            (tipo, modo, status, itens_json, indice_atual, resultados_json, criado_em, atualizado_em)
        VALUES (?, ?, 'ATIVO', ?, 0, '[]', ?, ?)
        """,
        (tipo, modo, json.dumps(itens, ensure_ascii=False), agora, agora),
    )
    row = conn.execute("SELECT * FROM bridge_jobs WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return _decodificar_job(row)


def obter_job_ativo(conn) -> dict | None:
    row = conn.execute(
        """
        SELECT * FROM bridge_jobs
        WHERE status IN ('ATIVO', 'PAUSADO')
        ORDER BY id DESC LIMIT 1
        """
    ).fetchone()
    return _decodificar_job(row)


def atualizar_job(
    conn,
    job_id: int,
    status: str | None = None,
    indice_atual: int | None = None,
    resultados: list[dict] | None = None,
    resultado_append: dict | None = None,
) -> dict | None:
    row = conn.execute("SELECT * FROM bridge_jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        return None
    novo_status = status if status is not None else row["status"]
    novo_indice = int(indice_atual) if indice_atual is not None else int(row["indice_atual"])
    if resultados is not None:
        novos_res = resultados
    else:
        try:
            novos_res = json.loads(row["resultados_json"] or "[]")
        except json.JSONDecodeError:
            novos_res = []
        if resultado_append is not None:
            novos_res.append(resultado_append)
    agora = agora_iso()
    conn.execute(
        """
        UPDATE bridge_jobs
        SET status = ?, indice_atual = ?, resultados_json = ?, atualizado_em = ?
        WHERE id = ?
        """,
        (novo_status, novo_indice, json.dumps(novos_res, ensure_ascii=False), agora, job_id),
    )
    atualizada = conn.execute("SELECT * FROM bridge_jobs WHERE id = ?", (job_id,)).fetchone()
    return _decodificar_job(atualizada)
