from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

import database
from schemas import LoteEstoqueIn, LoteUndoIn
from services.lote_estoque import (
    ConflitoUndoError,
    SnapshotNaoEncontradoError,
    aplicar_lote_estoque,
    desfazer_ultimo_lote,
    obter_ultimo_undo,
    simular_lote_estoque,
)

router = APIRouter()


@router.post("/api/estoque/lote/preview")
def preview_lote(body: LoteEstoqueIn):
    with database.get_conn() as conn:
        return simular_lote_estoque(conn, body)


@router.post("/api/estoque/lote/aplicar")
def aplicar_lote(body: LoteEstoqueIn):
    with database.get_conn() as conn:
        return aplicar_lote_estoque(conn, body)


@router.get("/api/estoque/lote/ultimo-undo")
def ultimo_undo():
    with database.get_conn() as conn:
        snap = obter_ultimo_undo(conn)
        return {"disponivel": snap is not None, "snapshot": snap}


@router.post("/api/estoque/lote/desfazer")
def desfazer_lote(body: LoteUndoIn):
    with database.get_conn() as conn:
        try:
            return desfazer_ultimo_lote(conn, body.token, body.ignorar_conflitos)
        except SnapshotNaoEncontradoError as exc:
            raise HTTPException(404, str(exc))
        except ConflitoUndoError as exc:
            return JSONResponse(
                status_code=409,
                content={"detail": str(exc), "conflitos": exc.conflitos},
            )
