from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ColecaoUpdate(BaseModel):
    jogo: Optional[Literal["YGO", "PKM"]] = None
    nome_exibicao: Optional[str] = None


class EstoqueUpdate(BaseModel):
    idioma: Optional[str] = None
    qualidade: Optional[str] = None
    raridade: Optional[str] = None
    status: Optional[str] = None
    quantidade: Optional[int] = None
    preco_venda_centavos: Optional[int] = None
    limpar_preco: bool = False
    observacao: Optional[str] = None


class NovaVariante(BaseModel):
    catalogo_id: int
    idioma: str = ""
    qualidade: str = ""
    raridade: str = ""
    status: str = ""
    quantidade: int = 0
    preco_venda_centavos: Optional[int] = None
    observacao: str = ""


class PrecificacaoLote(BaseModel):
    base: str = "min"
    percentual: float = 0.0
    piso_centavos: int = 50
    arredondamento_centavos: int = 10
    escopo: str = "sem_preco"


class ReprecificacaoSeletiva(BaseModel):
    itens_ids: list[int]
    base: str = "min"
    percentual: float = 0.0
    piso_centavos: int = 50
    arredondamento_centavos: int = 10


class AplicarConciliacaoItem(BaseModel):
    acao: str
    estoque_item_id: Optional[int] = None
    idestoque_myp: str = ""
    idproduto: str = ""
    codigo: str = ""
    nome: str = ""
    idioma: str = ""
    qualidade: str = ""
    raridade: str = ""
    status: str = ""
    quantidade: int = 0
    preco_centavos: Optional[int] = None
    min_preco_centavos: Optional[int] = None
    med_preco_centavos: Optional[int] = None


class AplicarConciliacaoPayload(BaseModel):
    colecao_id: int
    itens: list[AplicarConciliacaoItem]


class AplicarYugipediaItem(BaseModel):
    catalogo_id: int
    raridade_padrao: str
    raridades_possiveis: list[str]
    atualizar_linhas_estoque: bool = True


class AplicarYugipediaPayload(BaseModel):
    colecao_id: int
    itens: list[AplicarYugipediaItem]


class CompraItemIn(BaseModel):
    colecao_id: Optional[int] = None
    descricao: str
    quantidade: int = 1
    valor_centavos: int

    @field_validator("valor_centavos", mode="before")
    @classmethod
    def rejeitar_float_valor(cls, v):
        return _validar_int_centavos(v)


class CompraCreate(BaseModel):
    data: str
    tipo: str
    descricao: str
    colecao_id: Optional[int] = None
    valor_total_centavos: Optional[int] = None
    observacao: str = ""
    fornecedor: str = ""
    frete_centavos: int = 0
    desconto_centavos: int = 0
    jogo: str = "YGO"
    itens: list[CompraItemIn] = []

    @field_validator("valor_total_centavos", "frete_centavos", "desconto_centavos", mode="before")
    @classmethod
    def rejeitar_float_compra(cls, v):
        return _validar_int_centavos(v)


class CompraUpdate(BaseModel):
    data: Optional[str] = None
    tipo: Optional[str] = None
    descricao: Optional[str] = None
    colecao_id: Optional[int] = None
    valor_total_centavos: Optional[int] = None
    observacao: Optional[str] = None
    fornecedor: Optional[str] = None
    frete_centavos: Optional[int] = None
    desconto_centavos: Optional[int] = None
    jogo: Optional[str] = None
    itens: Optional[list[CompraItemIn]] = None

    @field_validator("valor_total_centavos", "frete_centavos", "desconto_centavos", mode="before")
    @classmethod
    def rejeitar_float_compra_upd(cls, v):
        return _validar_int_centavos(v)


class CompraDuplicarIn(BaseModel):
    data: Optional[str] = None


class DespesaCreate(BaseModel):
    data: str
    categoria: str
    descricao: str
    valor_centavos: int


class DespesaUpdate(BaseModel):
    data: Optional[str] = None
    categoria: Optional[str] = None
    descricao: Optional[str] = None
    valor_centavos: Optional[int] = None

    @field_validator("valor_centavos", mode="before")
    @classmethod
    def rejeitar_float_desp_upd(cls, v):
        return _validar_int_centavos(v)


class DespesaDuplicarIn(BaseModel):
    data: Optional[str] = None


class ClienteIn(BaseModel):
    nome: str
    apelido_myp: str = ""
    whatsapp: str = ""
    cidade: str = ""
    observacao: str = ""
    cpf: str = ""
    email: str = ""
    cep: str = ""
    logradouro: str = ""
    numero: str = ""
    complemento: str = ""
    bairro: str = ""
    uf: str = ""


class VendaItemIn(BaseModel):
    estoque_item_id: int
    quantidade: int
    preco_unitario_centavos: int


class VendaCreate(BaseModel):
    data: str
    canal: str
    cliente_id: Optional[int] = None
    comprador: str = ""
    salvar_cliente_novo: bool = False
    comprador_dados: Optional["PedidoMypCompradorIn"] = None
    codigo_rastreio: str = ""
    transportadora: str = ""
    desconto_centavos: int = 0
    forma_pagamento: str = "PIX"
    status_pagamento: str = "PAGO"
    taxa_myp_centavos: int = 0
    frete_recebido_centavos: int = 0
    frete_custo_real_centavos: int = 0
    custo_embalagem_centavos: int = 0
    observacao: str = ""
    marcar_pendente_myp: bool = True
    reserva_id: Optional[int] = None
    itens: list[VendaItemIn]


class VendaUpdate(BaseModel):
    status_pagamento: Optional[str] = None
    forma_pagamento: Optional[str] = None
    observacao: Optional[str] = None
    cliente_id: Optional[int] = None
    comprador: Optional[str] = None


class PedidoMypCompradorIn(BaseModel):
    nome: str = ""
    apelido_myp: str = ""
    cidade: str = ""
    cpf: str = ""
    email: str = ""
    cep: str = ""
    logradouro: str = ""
    numero: str = ""
    complemento: str = ""
    bairro: str = ""
    uf: str = ""


class PedidoMypValoresIn(BaseModel):
    subtotal_centavos: int = 0
    frete_recebido_centavos: int = 0
    frete_modalidade: str = ""
    taxa_myp_centavos: int = 0
    taxa_pct: float = 0.0
    liquido_myp_centavos: int = 0


class PedidoMypItemIn(BaseModel):
    idestoque_myp: str = ""
    idproduto: str = ""
    codigo: str = ""
    nome: str = ""
    idioma: str = ""
    raridade: str = ""
    qualidade: str = ""
    quantidade: int = 1
    preco_unitario_centavos: int = 0
    total_centavos: int = 0


class PedidoMypRastreioIn(BaseModel):
    codigo_rastreio: str = ""
    transportadora: str = ""


class PedidoMypImportIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_id: str = Field(default="controle_ygo_pedido_myp_v1", alias="schema")
    pedido_id: str
    data: str
    status_pagamento: str = "PAGO"
    comprador: PedidoMypCompradorIn = PedidoMypCompradorIn()
    rastreio: Optional[PedidoMypRastreioIn] = None
    valores: PedidoMypValoresIn = PedidoMypValoresIn()
    itens: list[PedidoMypItemIn] = []


class CasarListaIn(BaseModel):
    texto: str
    apenas_com_preco: bool = False


class ReservaItemIn(BaseModel):
    estoque_item_id: int
    quantidade: int
    preco_unitario_centavos: int


class ReservaCreate(BaseModel):
    valido_ate: str
    cliente_id: Optional[int] = None
    comprador: str = ""
    observacao: str = ""
    itens: list[ReservaItemIn]


class ReservaUpdate(BaseModel):
    status: Optional[str] = None
    valido_ate: Optional[str] = None
    estender_dias: Optional[int] = None
    observacao: Optional[str] = None
    cliente_id: Optional[int] = None
    comprador: Optional[str] = None
    itens: Optional[list[ReservaItemIn]] = None


class ReprecificacaoLoteAcaoIn(BaseModel):
    modo: Literal["base_min", "base_med", "percentual_atual", "delta_centavos", "fixo_centavos"]
    percentual: float = 0.0
    valor_centavos: int = 0
    piso_centavos: int = 50
    arredondamento_centavos: int = 10

    @field_validator("valor_centavos", "piso_centavos", "arredondamento_centavos", mode="before")
    @classmethod
    def rejeitar_float_centavos(cls, v):
        if isinstance(v, float):
            raise ValueError("Valores em centavos devem ser inteiros, nunca float.")
        return v


class LoteEstoqueIn(BaseModel):
    itens_ids: list[int] = Field(min_length=1)
    observacao: Optional[str] = None
    modo_observacao: Optional[Literal["substituir", "anexar", "limpar"]] = None
    idioma: Optional[str] = None
    qualidade: Optional[str] = None
    raridade: Optional[str] = None
    status: Optional[str] = None
    quantidade_modo: Optional[Literal["definir", "somar", "zerar"]] = None
    quantidade_valor: Optional[int] = None
    reprecificar: Optional[ReprecificacaoLoteAcaoIn] = None
    entrada_estoque_em: Optional[str] = None

    @field_validator("entrada_estoque_em", mode="before")
    @classmethod
    def validar_entrada_estoque_em(cls, v):
        if v is None:
            return None
        texto = str(v).strip()
        if not texto:
            return None
        try:
            dt = datetime.strptime(texto, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("entrada_estoque_em deve estar no formato YYYY-MM-DD.") from exc
        if dt.strftime("%Y-%m-%d") != texto:
            raise ValueError("entrada_estoque_em deve estar no formato YYYY-MM-DD.")
        return texto


class LoteUndoIn(BaseModel):
    token: str
    ignorar_conflitos: bool = False


def _validar_int_centavos(v):
    if isinstance(v, float):
        raise ValueError("Valores em centavos devem ser inteiros, nunca float.")
    return v


class RegraPastaIn(BaseModel):
    id: str
    nome: str
    ativa: bool = True
    destino: str
    raridades_termos: Optional[list[str]] = None
    preco_min_centavos: Optional[int] = None
    preco_max_centavos: Optional[int] = None

    @field_validator("preco_min_centavos", "preco_max_centavos", mode="before")
    @classmethod
    def rejeitar_float_centavos(cls, v):
        return _validar_int_centavos(v)


class RegrasPastasPayload(BaseModel):
    regras: list[RegraPastaIn] = Field(min_length=1)
    jogo: Literal["YGO", "PKM"] = "YGO"


class ClassificadorSimularIn(BaseModel):
    colecao_id: Optional[int] = None
    apenas_sem_pasta: bool = True
    apenas_em_estoque: bool = True
    jogo: Optional[Literal["YGO", "PKM"]] = None


class ClassificadorAplicarItemIn(BaseModel):
    estoque_item_id: int
    pasta: str


class ClassificadorAplicarIn(BaseModel):
    itens: list[ClassificadorAplicarItemIn] = Field(min_length=1)


class MesclarDuplicadasIn(BaseModel):
    itens_ids: list[int] = Field(min_length=2)
