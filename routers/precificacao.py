import csv
import io

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

import database
from schemas import ConfigPrecificacaoIn, LivroOfertasJsonIn, PrecificacaoLote
from services.livro_ofertas import (
    carregar_config_precificacao,
    gerar_fila_cotacao_colecao,
    importar_livro_ofertas_registros,
    salvar_config_precificacao,
)
from services.precificacao import simular_precificacao_lote

router = APIRouter()


@router.get("/api/precificacao/config")
def obter_config_precificacao():
    with database.get_conn() as conn:
        return carregar_config_precificacao(conn)


@router.put("/api/precificacao/config")
def atualizar_config_precificacao(body: ConfigPrecificacaoIn):
    with database.get_conn() as conn:
        return salvar_config_precificacao(conn, body.model_dump())


@router.post("/api/colecoes/{colecao_id}/precificar-lote/preview")
def preview_precificacao_lote(colecao_id: int, body: PrecificacaoLote):
    with database.get_conn() as conn:
        sim = simular_precificacao_lote(conn, colecao_id, body)
        for it in sim["itens"]:
            it.pop("_raw", None)
        return sim


@router.get("/api/colecoes/{colecao_id}/fila-cotacao")
def obter_fila_cotacao(
    colecao_id: int,
    modo: str = "inteligente",
    min_preco_centavos: int = 200,
    formato: str = "json",
):
    with database.get_conn() as conn:
        fila = gerar_fila_cotacao_colecao(conn, colecao_id, modo=modo, min_preco_centavos=min_preco_centavos)
        if not fila.get("colecao_slug"):
            raise HTTPException(404, "Coleção não encontrada.")

        if formato.lower() == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf, delimiter=";")
            writer.writerow(["idproduto", "codigo", "nome", "jogo", "url", "multi_raridade", "qtd_estoque"])
            for it in fila["itens"]:
                writer.writerow([
                    it["idproduto"],
                    it["codigo"],
                    it["nome"],
                    it["jogo"],
                    it["url"],
                    "1" if it["multi_raridade"] else "0",
                    it["qtd_estoque"],
                ])
            csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
            nome_arq = f"fila_cotacao_{fila['colecao_slug']}.csv"
            return Response(
                content=csv_bytes,
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{nome_arq}"'},
            )
        return fila


@router.post("/api/importar/livro-ofertas-json")
def importar_livro_ofertas_json(body: LivroOfertasJsonIn):
    registros = []
    for of in body.ofertas:
        registros.append({
            "idproduto": body.idproduto,
            "codigo": body.codigo,
            "nome": body.nome,
            "raridade": of.raridade,
            "qualidade": of.qualidade,
            "idioma": of.idioma,
            "quantidade": of.quantidade,
            "preco_centavos": of.preco_centavos,
            "vendedor": of.vendedor,
        })
    with database.get_conn() as conn:
        return importar_livro_ofertas_registros(conn, registros, colecao_id_forcado=body.colecao_id)
