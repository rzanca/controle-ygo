export const state = {
  colecoesCache: [],
  itensColecaoAtual: [],
  opcoesColecaoAtual: {},
  diffAtual: null,
  yugiPreviewAtual: null,
  yugiMapaCustom: {}, // { "Grand Master Rare": "Starlight Rare" | "__IGNORAR__" | "__MANTER__" }
  carrinhoVenda: [],
  clientesCache: [],
  vendasCache: [],
  resultadosBuscaVenda: [],
  selecionarClienteAposSalvar: false,
};

export const OPCOES_PADRAO = {
  idiomas: ['PT', 'EN', 'ES', 'FR', 'GR', 'IT', 'JP', 'KO', 'RS', 'CH', 'TH'],
  qualidades: [
    'NM - Quase nova',
    'SP - Pouco jogada',
    'MP - Muito jogada',
    'HP - Jogada demais',
    'DM - Danificada',
  ],
  status: ['Vender', 'Exibir'],
};

export const FORMA_PGTO_LABEL = {
  PIX: 'PIX',
  DINHEIRO: 'Dinheiro',
  CARTAO: 'Cartão',
  SALDO_MYP: 'Saldo MYP',
  CONTA_TROCA: 'Conta / Troca',
};
