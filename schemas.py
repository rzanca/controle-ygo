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
    ignorar_multi_raridade: bool = True
    ignorar_raridade_premium: bool = False
    preservar_manuais: bool = False
    max_queda_pct: Optional[float] = None
    usar_tiers: bool = False
    itens_ids_permitidos: Optional[list[int]] = None


class TierPrecificacaoIn(BaseModel):
    nome: str
    ate_centavos: Optional[int] = None
    base: str = "livro_p2"
    percentual: float = 0.0
    piso_centavos: int = 50
    arredondamento_centavos: int = 10
    revisao_manual: bool = False


class ConfigPrecificacaoIn(BaseModel):
    meu_apelido_myp: str = ""
    taxa_myp_pct: float = 11.0
    max_queda_pct: float = 25.0
    bloquear_multi_raridade: bool = True
    preservar_manuais: bool = True
    raridades_premium_ygo: list[str] = Field(default_factory=list)
    raridades_premium_pkm: list[str] = Field(default_factory=list)
    fator_qualidade: dict[str, float] = Field(default_factory=dict)
    fator_idioma_outros: float = 0.90
    tiers_ativos: bool = False
    tiers: list[TierPrecificacaoIn] = Field(default_factory=list)


class LivroOfertaItemIn(BaseModel):
    raridade: str = ""
    qualidade: str = "NM"
    idioma: str = "PT"
    quantidade: int = 1
    preco_centavos: int
    vendedor: str = ""

    @field_validator("preco_centavos", mode="before")
    @classmethod
    def validar_preco_livro(cls, v):
        return _validar_int_centavos(v)


class LivroOfertasJsonIn(BaseModel):
    schema_id: str = Field(default="controle_ygo_livro_myp_v1", alias="schema")
    colecao_id: Optional[int] = None
    jogo: str = "YGO"
    idproduto: str
    codigo: str = ""
    nome: str = ""
    ofertas: list[LivroOfertaItemIn] = Field(default_factory=list)
    model_config = ConfigDict(populate_by_name=True)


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
    frete_recebido_centavos: Optional[int] = None
    frete_custo_real_centavos: Optional[int] = None
    custo_embalagem_centavos: Optional[int] = None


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


class BridgeConfigUpdateIn(BaseModel):
    ativo: Optional[bool] = None
    backup_antes_mutacao: Optional[bool] = None


class BridgeInboxPatchIn(BaseModel):
    status: Literal["PENDENTE", "CONSUMIDO", "DESCARTADO"]
    colecao_id: Optional[int] = None


class BridgeJobCreateIn(BaseModel):
    tipo: Literal["ATUALIZAR_COTACOES", "ATUALIZAR_LIVRO", "CONFERIR_PEDIDOS"]
    modo: Literal["FETCH_LEITURA", "NAVEGACAO"] = "FETCH_LEITURA"
    itens: list[dict] = Field(default_factory=list)


class BridgeJobPatchIn(BaseModel):
    status: Optional[Literal["ATIVO", "PAUSADO", "CONCLUIDO", "ABORTADO"]] = None
    indice_atual: Optional[int] = Field(default=None, ge=0)
    resultados: Optional[list[dict]] = None
    resultado_append: Optional[dict] = None


class BridgeSyncColecaoIn(BaseModel):
    colecao_id: Optional[int] = None
    nome_slug: str
    nome_exibicao: Optional[str] = None
    jogo: Optional[str] = None
    myp_idedicao: str = ""
    myp_idmarca: str = ""
    myp_url: str = ""
    opcoes: Optional[dict] = None
    catalogo: list[dict] = Field(default_factory=list)
    estoque_cadastrado: list[dict] = Field(default_factory=list)


class BridgeConfirmarItemIn(BaseModel):
    item_id_local: Optional[int | str] = None
    idestoque_final: str = ""
    idproduto: str = ""
    codigo: str = ""
    nome: str = ""
    idioma: str = ""
    qualidade: str = ""
    raridade: str = ""
    status: str = ""
    quantidade: int | str = 0
    preco: str = ""
    acao: str = ""
    sync_resultado: str
    detalhe: str = ""
    colecao_id: Optional[int] = None


class BridgeFinalizarSyncIn(BaseModel):
    colecao_id: Optional[int] = None
    colecao_slug: str = ""
    detalhes: list[dict] = Field(default_factory=list)


class BridgeLivroOfertasIn(BaseModel):
    colecao_id: Optional[int] = None
    myp_idedicao: str = ""
    nome_slug: str = ""
    registros: list[dict] = Field(default_factory=list)


class BridgeYugipediaIn(BaseModel):
    colecao_id: Optional[int] = None
    nome_set: str = ""
    yugipedia_url: str = ""
    registros: list[dict] = Field(default_factory=list)


class BridgeVincularColecaoIn(BaseModel):
    colecao_id: int


class BridgePedidoStatusItemIn(BaseModel):
    pedido_id: str
    data: str = ""
    comprador: str = ""
    status_myp: str = ""
    status_pagamento: str = ""
    valor_centavos: int = 0
    url: str = ""

    @field_validator("valor_centavos", mode="before")
    @classmethod
    def validar_valor_centavos(cls, v):
        return _validar_int_centavos(v)


class BridgePedidosStatusIn(BaseModel):
    pedidos: list[BridgePedidoStatusItemIn] = Field(default_factory=list)
