from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

import database
from schemas import (
    BridgeConfigUpdateIn,
    BridgeConfirmarItemIn,
    BridgeFinalizarSyncIn,
    BridgeInboxPatchIn,
    BridgeJobCreateIn,
    BridgeJobPatchIn,
    BridgeLivroOfertasIn,
    BridgePedidosStatusIn,
    BridgeSyncColecaoIn,
    BridgeVincularColecaoIn,
    BridgeYugipediaIn,
    PedidoMypImportIn,
)
from services import backup, bridge as bridge_svc, bridge_myp, bridge_pedidos

router = APIRouter()

ORIGENS_LOCAIS = {"http://127.0.0.1:8000", "http://localhost:8000"}


def exigir_token_bridge(
    x_ygo_bridge_token: str | None = Header(default=None, alias="X-YGO-Bridge-Token"),
) -> dict:
    with database.get_conn() as conn:
        try:
            return bridge_svc.validar_token_bridge(conn, x_ygo_bridge_token)
        except bridge_svc.BridgeDisabledError as exc:
            raise HTTPException(503, str(exc))
        except bridge_svc.BridgeAuthError as exc:
            raise HTTPException(401, str(exc))


def exigir_local_ou_token_bridge(
    request: Request,
    x_ygo_bridge_token: str | None = Header(default=None, alias="X-YGO-Bridge-Token"),
) -> None:
    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    eh_externo = bool(origin) and origin not in ORIGENS_LOCAIS
    if x_ygo_bridge_token is not None or eh_externo:
        exigir_token_bridge(x_ygo_bridge_token)


@router.get("/api/bridge/config")
def obter_config_bridge(revelar: int = Query(0)):
    with database.get_conn() as conn:
        cfg = bridge_svc.obter_ou_criar_config_bridge(conn)
        res = bridge_svc.mascarar_config_bridge(cfg, revelar_token=bool(revelar))
        res["versao_ponte"] = bridge_svc.VERSAO_PONTE
        res["inbox_pendentes"] = bridge_svc.contar_inbox_pendentes_por_tipo(conn)
        res["job_ativo"] = bridge_svc.obter_job_ativo(conn)
        pre_bkps = [b for b in backup.listar_backups() if b.get("tipo") == "PRE_BRIDGE"]
        res["backups_pre_bridge"] = pre_bkps[:5]
        cols_url = conn.execute(
            """
            SELECT id, nome_slug, nome_exibicao, COALESCE(NULLIF(jogo, ''), 'YGO') AS jogo,
                   COALESCE(myp_idedicao, '') AS myp_idedicao,
                   COALESCE(myp_idmarca, '') AS myp_idmarca,
                   COALESCE(myp_url, '') AS myp_url,
                   ultima_cotacao_em
            FROM colecoes
            WHERE TRIM(COALESCE(myp_url, '')) != ''
            ORDER BY nome_exibicao ASC
            """
        ).fetchall()
        res["colecoes_com_url"] = [dict(r) for r in cols_url]
        return res


@router.put("/api/bridge/config")
def salvar_config_bridge(body: BridgeConfigUpdateIn):
    with database.get_conn() as conn:
        cfg = bridge_svc.atualizar_config_bridge(conn, body.model_dump(exclude_none=True))
        res = bridge_svc.mascarar_config_bridge(cfg, revelar_token=False)
        res["versao_ponte"] = bridge_svc.VERSAO_PONTE
        return res


@router.post("/api/bridge/config/rotacionar-token")
def rotacionar_token_bridge():
    with database.get_conn() as conn:
        cfg = bridge_svc.rotacionar_token_bridge(conn)
        res = bridge_svc.mascarar_config_bridge(cfg, revelar_token=True)
        res["versao_ponte"] = bridge_svc.VERSAO_PONTE
        return res


@router.get("/api/bridge/inbox")
def listar_inbox_bridge(status: str = Query("PENDENTE"), tipo: str = Query("")):
    with database.get_conn() as conn:
        return {
            "itens": bridge_svc.listar_inbox(conn, status=status, tipo=tipo),
            "pendentes": bridge_svc.contar_inbox_pendentes_por_tipo(conn),
        }


@router.get("/api/bridge/inbox/{inbox_id}")
def obter_inbox_bridge(inbox_id: int):
    with database.get_conn() as conn:
        det = bridge_svc.obter_inbox_detalhe(conn, inbox_id)
        if not det:
            raise HTTPException(404, "Item da caixa de entrada não encontrado.")
        return det


@router.patch("/api/bridge/inbox/{inbox_id}")
def atualizar_inbox_bridge(inbox_id: int, body: BridgeInboxPatchIn):
    with database.get_conn() as conn:
        det = bridge_svc.atualizar_inbox_status(conn, inbox_id, body.status, body.colecao_id)
        if not det:
            raise HTTPException(404, "Item da caixa de entrada não encontrado.")
        return det


@router.post("/api/bridge/jobs", dependencies=[Depends(exigir_local_ou_token_bridge)])
def criar_job_bridge(body: BridgeJobCreateIn):
    with database.get_conn() as conn:
        return bridge_svc.criar_job(conn, body.tipo, body.modo, body.itens)


@router.get("/api/bridge/jobs/ativo", dependencies=[Depends(exigir_local_ou_token_bridge)])
def obter_job_ativo_bridge():
    with database.get_conn() as conn:
        return {"job": bridge_svc.obter_job_ativo(conn)}


@router.patch("/api/bridge/jobs/{job_id}", dependencies=[Depends(exigir_local_ou_token_bridge)])
def atualizar_job_bridge(job_id: int, body: BridgeJobPatchIn):
    with database.get_conn() as conn:
        job = bridge_svc.atualizar_job(
            conn,
            job_id,
            status=body.status,
            indice_atual=body.indice_atual,
            resultados=body.resultados,
            resultado_append=body.resultado_append,
        )
        if not job:
            raise HTTPException(404, "Job não encontrado.")
        return job


@router.get("/api/bridge/ping", dependencies=[Depends(exigir_token_bridge)])
def ping_bridge():
    with database.get_conn() as conn:
        cont = bridge_svc.contar_inbox_pendentes_por_tipo(conn)
        job = bridge_svc.obter_job_ativo(conn)
        total_col = conn.execute("SELECT COUNT(*) FROM colecoes").fetchone()[0]
        return {
            "ok": True,
            "versao_ponte": bridge_svc.VERSAO_PONTE,
            "inbox_pendentes": cont["total"],
            "job_ativo_id": job["id"] if job else None,
            "total_colecoes": int(total_col),
        }


@router.get("/api/bridge/colecoes", dependencies=[Depends(exigir_token_bridge)])
def listar_colecoes_bridge(jogo: str = Query("")):
    jogo_norm = database.normalizar_jogo(jogo)
    where_sql = "WHERE c.jogo = ?" if jogo_norm else ""
    params = (jogo_norm,) if jogo_norm else ()
    with database.get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT
                c.id,
                c.nome_slug,
                c.nome_exibicao,
                COALESCE(NULLIF(c.jogo, ''), 'YGO') AS jogo,
                COALESCE(c.myp_idedicao, '') AS myp_idedicao,
                COALESCE(c.myp_idmarca, '') AS myp_idmarca,
                COALESCE(c.myp_url, '') AS myp_url,
                COALESCE(c.yugipedia_url, '') AS yugipedia_url,
                c.ultima_cotacao_em,
                COALESCE(SUM(CASE WHEN e.sincronizado_myp = 0 AND (e.quantidade > 0 OR e.ja_no_myp = 1) THEN 1 ELSE 0 END), 0) AS pendentes_sync
            FROM colecoes c
            LEFT JOIN catalogo_cartas cat ON cat.colecao_id = c.id
            LEFT JOIN estoque_itens e ON e.catalogo_id = cat.id
            {where_sql}
            GROUP BY c.id
            ORDER BY c.nome_exibicao ASC
            """,
            params,
        ).fetchall()
        return {"colecoes": [dict(r) for r in rows]}


@router.post("/api/bridge/myp/sincronizar-colecao", dependencies=[Depends(exigir_token_bridge)])
def sincronizar_colecao_bridge(body: BridgeSyncColecaoIn):
    with database.get_conn() as conn:
        return bridge_myp.sincronizar_colecao_myp_bridge(conn, body)


@router.get("/api/bridge/myp/pendentes", dependencies=[Depends(exigir_token_bridge)])
def obter_pendentes_bridge(
    colecao_id: int | None = Query(default=None),
    myp_idedicao: str = Query(""),
    nome_slug: str = Query(""),
    modo: str = Query("pendentes"),
    criar_backup: bool = Query(True),
):
    with database.get_conn() as conn:
        try:
            return bridge_myp.obter_pendentes_myp_bridge(
                conn,
                colecao_id=colecao_id,
                myp_idedicao=myp_idedicao,
                nome_slug=nome_slug,
                modo=modo,
                criar_backup=criar_backup,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc))
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@router.post("/api/bridge/myp/confirmar-item", dependencies=[Depends(exigir_token_bridge)])
def confirmar_item_bridge(body: BridgeConfirmarItemIn):
    with database.get_conn() as conn:
        return bridge_myp.confirmar_item_myp_bridge(conn, body)


@router.post("/api/bridge/myp/finalizar-sync", dependencies=[Depends(exigir_token_bridge)])
def finalizar_sync_bridge(body: BridgeFinalizarSyncIn):
    with database.get_conn() as conn:
        return bridge_myp.finalizar_sync_myp_bridge(conn, body)


@router.get("/api/bridge/myp/fila-cotacao", dependencies=[Depends(exigir_token_bridge)])
def obter_fila_cotacao_myp_bridge(
    colecao_id: int | None = Query(default=None),
    myp_idedicao: str = Query(""),
    nome_slug: str = Query(""),
    modo: str = Query("inteligente"),
    min_preco_centavos: int = Query(200),
):
    with database.get_conn() as conn:
        try:
            return bridge_myp.obter_fila_cotacao_bridge(
                conn,
                colecao_id=colecao_id,
                myp_idedicao=myp_idedicao,
                nome_slug=nome_slug,
                modo=modo,
                min_preco_centavos=min_preco_centavos,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc))


@router.post("/api/bridge/myp/livro-ofertas", dependencies=[Depends(exigir_token_bridge)])
def importar_livro_ofertas_myp_bridge(body: BridgeLivroOfertasIn):
    with database.get_conn() as conn:
        return bridge_myp.importar_livro_ofertas_bridge(conn, body)


@router.post("/api/bridge/yugipedia", dependencies=[Depends(exigir_token_bridge)])
def enviar_yugipedia_bridge(body: BridgeYugipediaIn):
    with database.get_conn() as conn:
        try:
            return bridge_pedidos.processar_yugipedia_bridge(conn, body)
        except LookupError as exc:
            raise HTTPException(404, str(exc))


@router.post("/api/bridge/inbox/{inbox_id}/vincular-colecao")
def vincular_colecao_inbox_bridge(inbox_id: int, body: BridgeVincularColecaoIn):
    with database.get_conn() as conn:
        try:
            return bridge_pedidos.vincular_colecao_inbox_yugipedia(conn, inbox_id, body.colecao_id)
        except LookupError as exc:
            raise HTTPException(404, str(exc))


@router.post("/api/bridge/myp/pedido", dependencies=[Depends(exigir_token_bridge)])
def receber_pedido_bridge(body: PedidoMypImportIn):
    with database.get_conn() as conn:
        return bridge_pedidos.receber_pedido_myp_bridge(conn, body)


@router.post("/api/bridge/myp/pedidos-status", dependencies=[Depends(exigir_token_bridge)])
def conferir_status_pedidos_bridge(body: BridgePedidosStatusIn):
    with database.get_conn() as conn:
        return bridge_pedidos.conferir_pedidos_status_bridge(conn, body)


@router.get("/api/bridge/myp/pedido/{pedido_id}/rastreio", dependencies=[Depends(exigir_token_bridge)])
def obter_rastreio_pedido_myp_bridge(pedido_id: str):
    with database.get_conn() as conn:
        return bridge_pedidos.obter_rastreio_pedido_bridge(conn, pedido_id)
