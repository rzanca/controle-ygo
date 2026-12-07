import {
  abrirModalCliente,
  carregarClientes,
  excluirCliente,
  fecharModalCliente,
  salvarClienteModal,
  verVendasDoCliente,
} from './clientes.js';
import { carregarDashboard, irParaSemPreco } from './dashboard.js';
import {
  abrirModalVar,
  alterarQtd,
  aplicarPrecificacaoLote,
  carregarColecoes,
  carregarItensColecao,
  confirmarNovaVariante,
  exportarMYP,
  fecharModalVar,
  filtrarSemPrecoColecao,
  importarLogSyncRapido,
  marcarSincronizado,
  renderizarTabelaEstoque,
  salvarCampo,
  salvarPreco,
} from './estoque.js';
import {
  carregarCompras,
  carregarDespesas,
  excluirCompra,
  excluirDespesa,
  salvarCompra,
  salvarDespesa,
} from './financeiro.js';
import {
  alternarAplicarYugi,
  aplicarConciliacao,
  aplicarYugipediaConfirmado,
  carregarSyncLogs,
  definirMapaRaridade,
  enviarCSV,
  marcarDiffs,
  marcarTodosYugi,
  renderizarPreviewYugipedia,
  trocarMatchYugipedia,
  trocarRaridadePadraoYugi,
} from './importar.js';
import {
  abrirDetalheVenda,
  abrirSubTabVenda,
  addCarrinhoIdx,
  ajustarQtdCarrinho,
  alternarCanalVenda,
  alternarStatusVenda,
  aoTrocarClienteVenda,
  atualizarPrecoCarrinho,
  atualizarQtdCarrinho,
  atualizarResumoVenda,
  buscarCartasVenda,
  carregarVendas,
  carregarVendasDebounced,
  copiarResumoWhatsApp,
  excluirVenda,
  exportarVendasCSV,
  fecharModalVendaDetalhe,
  limparFiltrosVendas,
  recalcularTaxaPct,
  removerItemCarrinho,
  salvarObsVenda,
  salvarVenda,
} from './vendas.js';

export function abrirTab(nome, btn) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById('tab-' + nome).classList.add('active');
  document.querySelectorAll('.nav button').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (nome === 'dashboard') carregarDashboard();
  if (nome === 'estoque') carregarColecoes().then(carregarItensColecao);
  if (nome === 'importar') {
    carregarColecoes();
    carregarSyncLogs();
  }
  if (nome === 'vendas') {
    carregarClientes().then(() => { carregarVendas(); });
  }
  if (nome === 'financeiro') {
    carregarColecoes();
    carregarCompras();
    carregarDespesas();
  }
}

Object.assign(window, {
  abrirTab,
  carregarDashboard,
  irParaSemPreco,
  carregarItensColecao,
  filtrarSemPrecoColecao,
  renderizarTabelaEstoque,
  alterarQtd,
  salvarCampo,
  salvarPreco,
  aplicarPrecificacaoLote,
  exportarMYP,
  marcarSincronizado,
  abrirModalVar,
  confirmarNovaVariante,
  fecharModalVar,
  importarLogSyncRapido,
  enviarCSV,
  definirMapaRaridade,
  trocarMatchYugipedia,
  trocarRaridadePadraoYugi,
  alternarAplicarYugi,
  marcarTodosYugi,
  renderizarPreviewYugipedia,
  aplicarYugipediaConfirmado,
  marcarDiffs,
  aplicarConciliacao,
  carregarSyncLogs,
  abrirSubTabVenda,
  carregarClientes,
  verVendasDoCliente,
  abrirModalCliente,
  fecharModalCliente,
  salvarClienteModal,
  excluirCliente,
  aoTrocarClienteVenda,
  alternarCanalVenda,
  buscarCartasVenda,
  addCarrinhoIdx,
  ajustarQtdCarrinho,
  atualizarQtdCarrinho,
  atualizarPrecoCarrinho,
  removerItemCarrinho,
  recalcularTaxaPct,
  atualizarResumoVenda,
  salvarVenda,
  carregarVendasDebounced,
  limparFiltrosVendas,
  exportarVendasCSV,
  carregarVendas,
  abrirDetalheVenda,
  fecharModalVendaDetalhe,
  alternarStatusVenda,
  salvarObsVenda,
  copiarResumoWhatsApp,
  excluirVenda,
  salvarCompra,
  excluirCompra,
  salvarDespesa,
  excluirDespesa,
});

const hoje = new Date().toISOString().slice(0, 10);
['v-data', 'cp-data', 'dp-data'].forEach(id => {
  const el = document.getElementById(id);
  if (el) el.value = hoje;
});

alternarCanalVenda();
carregarDashboard();
carregarColecoes();
