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
  estoqueSort: { col: null, dir: 'asc' },
  estoquePagina: 1,
  estoquePorPagina: [50, 100, 200].includes(Number(localStorage.getItem('ygo_est_por_pagina')))
    ? Number(localStorage.getItem('ygo_est_por_pagina'))
    : 100,
  estoqueFiltrados: [],
  estoqueFiltros: {
    q: '',
    somenteComEstoque: false,
    somenteSemPreco: false,
    sync: 'todos',
    pasta: '',
    raridades: [],
    idiomas: [],
    qualidades: [],
    status: '',
    precoMinCentavos: null,
    precoMaxCentavos: null,
    somenteReservadas: false,
    ocultarZeroMyp: false,
  },
  estoqueVisaoAtiva: 'tudo',
  estoqueVisoesCustom: [],
  estoqueSelecionados: new Set(),
  estoqueUltimoCheckId: null,
  lotePreviewAtual: null,
  ultimoUndoLote: null,
  radarItens: [],
  radarResumo: null,
  radarSelecionados: new Set(),
  reservaEmConversaoId: null,
  melhorEnvioSelecionadoPdv: null,
  arquivosImportacao: [],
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

export function obterListaOpcoes(chave, valorAtual = '') {
  const padrao = OPCOES_PADRAO[chave] || [];
  const doMyp = state.opcoesColecaoAtual[chave] || [];
  const mapaMyp = new Map(doMyp.map(v => [v.toLowerCase(), v]));
  const resultado = [];
  const vistos = new Set();
  const adicionar = (val) => {
    const limpo = String(val || '').trim();
    if (!limpo) return;
    const key = limpo.toLowerCase();
    if (vistos.has(key)) return;
    vistos.add(key);
    resultado.push(mapaMyp.get(key) || limpo);
  };
  padrao.forEach(adicionar);
  doMyp.forEach(adicionar);
  if (valorAtual) adicionar(valorAtual);
  return resultado;
}
