from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import database
from services import melhor_envio as me_svc

router = APIRouter()


class PacoteConfigIn(BaseModel):
    altura_cm: Optional[int] = None
    largura_cm: Optional[int] = None
    comprimento_cm: Optional[int] = None
    peso_kg: Optional[float] = None
    seguro_padrao: Optional[bool] = None


class RemetenteConfigIn(BaseModel):
    nome: str = ""
    cpf: str = ""
    email: str = ""
    telefone: str = ""
    cep: str = ""
    logradouro: str = ""
    numero: str = ""
    complemento: str = ""
    bairro: str = ""
    cidade: str = ""
    uf: str = ""


class MelhorEnvioConfigIn(BaseModel):
    ambiente: str = "sandbox"
    token: str = ""
    remetente: Optional[RemetenteConfigIn] = None
    pacote_padrao: Optional[PacoteConfigIn] = None


class CotarMelhorEnvioIn(BaseModel):
    venda_id: Optional[int] = None
    cep_destino: str = ""
    pacote: Optional[PacoteConfigIn] = None
    valor_seguro_centavos: Optional[int] = None


class CarrinhoMelhorEnvioIn(BaseModel):
    venda_id: int
    servico_id: int
    transportadora: str = ""
    pacote: Optional[PacoteConfigIn] = None
    preco_frete_centavos: Optional[int] = None


class RastreioVendaIn(BaseModel):
    codigo_rastreio: Optional[str] = None
    transportadora: Optional[str] = None
    sincronizar_melhor_envio: bool = False


@router.get("/api/envios/melhor-envio/config")
def obter_config_melhor_envio():
    with database.get_conn() as conn:
        cfg = me_svc.carregar_config_melhor_envio(conn)
        return me_svc.mascarar_config_melhor_envio(cfg)


@router.put("/api/envios/melhor-envio/config")
def salvar_config_melhor_envio(body: MelhorEnvioConfigIn):
    with database.get_conn() as conn:
        try:
            return me_svc.salvar_config_melhor_envio(conn, body.model_dump(exclude_none=True))
        except ValueError as exc:
            raise HTTPException(400, str(exc))


@router.post("/api/envios/melhor-envio/cotar")
def cotar_melhor_envio(body: CotarMelhorEnvioIn):
    with database.get_conn() as conn:
        try:
            pac = body.pacote.model_dump(exclude_none=True) if body.pacote else None
            servicos = me_svc.cotar_melhor_envio(
                conn,
                destino_cep=body.cep_destino,
                venda_id=body.venda_id,
                pacote_override=pac,
                valor_seguro_centavos=body.valor_seguro_centavos,
            )
            return {"servicos": servicos}
        except LookupError as exc:
            raise HTTPException(404, str(exc))
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(400, str(exc))


@router.post("/api/envios/melhor-envio/carrinho")
def enviar_carrinho_melhor_envio(body: CarrinhoMelhorEnvioIn):
    with database.get_conn() as conn:
        try:
            pac = body.pacote.model_dump(exclude_none=True) if body.pacote else None
            return me_svc.enviar_venda_para_carrinho(
                conn,
                venda_id=body.venda_id,
                servico_id=body.servico_id,
                transportadora=body.transportadora,
                pacote_override=pac,
                preco_frete_centavos=body.preco_frete_centavos,
            )
        except LookupError as exc:
            raise HTTPException(404, str(exc))
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(400, str(exc))


@router.post("/api/envios/vendas/{venda_id}/rastreio")
def atualizar_rastreio_venda(venda_id: int, body: RastreioVendaIn):
    with database.get_conn() as conn:
        if body.sincronizar_melhor_envio:
            try:
                return me_svc.consultar_rastreio_melhor_envio(conn, venda_id)
            except LookupError as exc:
                raise HTTPException(404, str(exc))
            except (ValueError, RuntimeError) as exc:
                raise HTTPException(400, str(exc))

        atual = conn.execute("SELECT id FROM vendas WHERE id = ?", (venda_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Venda não encontrada.")
        campos = []
        params = []
        if body.codigo_rastreio is not None:
            campos.append("codigo_rastreio = ?")
            params.append(body.codigo_rastreio.strip())
        if body.transportadora is not None:
            campos.append("transportadora = ?")
            params.append(body.transportadora.strip())
        if campos:
            params.append(venda_id)
            conn.execute(f"UPDATE vendas SET {', '.join(campos)} WHERE id = ?", params)
        nova = conn.execute(
            "SELECT id AS venda_id, codigo_rastreio, transportadora, melhor_envio_order_id, melhor_envio_status FROM vendas WHERE id = ?",
            (venda_id,),
        ).fetchone()
        return dict(nova)
