import { carregarClientes } from './clientes.js';
import { carregarReservas } from './reservas.js';
import { carregarVendas } from './vendas_historico.js';

export function abrirSubTabVenda(nome, btn) {
  document.querySelectorAll('#tab-vendas .subtab').forEach(el => el.classList.remove('active'));
  document.getElementById('vsub-' + nome).classList.add('active');
  document.querySelectorAll('#tab-vendas .subnav button').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (nome === 'historico') carregarVendas();
  if (nome === 'clientes') carregarClientes();
  if (nome === 'reservas') carregarReservas();
}

export {
  addCarrinhoIdx,
  adicionarItensAoCarrinhoExterno,
  ajustarQtdCarrinho,
  alternarCanalVenda,
  aoTeclarBuscaVenda,
  aoTrocarClienteVenda,
  atualizarPrecoCarrinho,
  atualizarQtdCarrinho,
  atualizarResumoVenda,
  buscarCartasVenda,
  cancelarVinculoReserva,
  recalcularTaxaPct,
  removerItemCarrinho,
  renderCarrinho,
  salvarComoReserva,
  salvarVenda,
} from './vendas_pdv.js';

export {
  abrirDetalheVenda,
  alternarStatusVenda,
  carregarVendas,
  carregarVendasDebounced,
  copiarResumoWhatsApp,
  excluirVenda,
  exportarVendasCSV,
  fecharModalVendaDetalhe,
  limparFiltrosVendas,
  salvarObsVenda,
} from './vendas_historico.js';

export {
  abrirModalImportarPedidoMyp,
  carregarPedidoMypNaVenda,
  fecharModalImportarPedidoMyp,
  lerClipboardPedidoMyp,
} from './vendas_myp.js';
