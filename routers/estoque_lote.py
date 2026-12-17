from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

import database
from schemas import (
    ClassificadorAplicarIn,
    ClassificadorSimularIn,
    LoteEstoqueIn,
    LoteUndoIn,
    RegrasPastasPayload,
)
from services.classificador_pastas import (
    aplicar_classificacao_pastas,
    carregar_regras_pastas,
    obter_regras_padrao,
    salvar_regras_pastas,
    simular_classificacao_pastas,
)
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


@router.get("/api/estoque/classificador/regras")
def obter_regras_classificador(jogo: str = "YGO"):
    jogo_norm = database.normalizar_jogo(jogo) or "YGO"
    with database.get_conn() as conn:
        return {
            "jogo": jogo_norm,
            "regras": carregar_regras_pastas(conn, jogo_norm),
            "padrao": obter_regras_padrao(jogo_norm),
        }


@router.put("/api/estoque/classificador/regras")
def atualizar_regras_classificador(body: RegrasPastasPayload):
    with database.get_conn() as conn:
        try:
            regras = salvar_regras_pastas(conn, body.regras, body.jogo)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        return {"jogo": body.jogo, "regras": regras}


@router.post("/api/estoque/classificador/simular")
def simular_classificador(body: ClassificadorSimularIn):
    with database.get_conn() as conn:
        return simular_classificacao_pastas(
            conn,
            colecao_id=body.colecao_id,
            apenas_sem_pasta=body.apenas_sem_pasta,
            apenas_em_estoque=body.apenas_em_estoque,
            jogo=body.jogo,
        )


@router.post("/api/estoque/classificador/aplicar")
def aplicar_classificador(body: ClassificadorAplicarIn):
    with database.get_conn() as conn:
        return aplicar_classificacao_pastas(conn, body.itens)
