import { atualizarBadgesGlobais } from './api.js';
import {
  abortarJobBridge,
  abrirItemInboxBridge,
  abrirModalBridge,
  alternarPausaJobBridge,
  carregarPainelBridge,
  criarJobBridge,
  descartarInboxBridge,
  fecharModalBridge,
  mostrarCopiarTokenBridge,
  rotacionarTokenBridge,
  salvarConfigBridge,
  vincularEAbrirYugiInbox,
} from './bridge.js';
import {
  abrirModalCliente,
  carregarClientes,
  excluirCliente,
  fecharModalCliente,
  salvarClienteModal,
  verVendasDoCliente,
} from './clientes.js';
import {
  abrirDestinoAlertaDashboard,
  abrirRelatorioMensal,
  aoAlternarGraficosDashboard,
  carregarDashboard,
  exportarRelatorioMensalCSV,
  fecharRelatorioMensal,
  irParaSemPreco,
} from './dashboard.js';
import {
  abrirModalVar,
  abrirSubTabEstoque,
  alterarQtd,
  alterarQuantidadeItem,
  aoMudarJogoEstoque,
  aplicarPrecificacaoLote,
  carregarColecoes,
  carregarItensColecao,
  confirmarNovaVariante,
  desempatarPrecosColecao,
  exportarMYP,
  fecharModalVar,
  filtrarSemPrecoColecao,
  importarLogSyncRapido,
  marcarSincronizado,
  ordenarEstoque,
  salvarCampo,
  salvarPreco,
  somarNaVarianteExistente,
  sugerirPrecoDesempateVar,
  verificarColisaoModalVar,
} from './estoque.js';
import {
  filtrarEstoqueDebounced,
  inicializarGridEstoque,
  limparFiltrosEstoque,
  mudarPaginaEstoque,
  mudarPorPaginaEstoque,
  renderizarTabelaEstoque,
} from './estoque_grid.js';
import {
  abrirEstoqueComPreset,
  alternarPainelFiltros,
  aplicarVisaoEstoque,
  excluirVisaoCustom,
  inicializarFiltrosEstoque,
  salvarVisaoAtualComoPreset,
} from './estoque_filtros.js';
import {
  alternarPainelPreset,
  alternarPresetSessao,
  atualizarCampoPreset,
  limparPresetSessao,
  renderizarPresetSessao,
} from './estoque_preset.js';
import {
  abrirModalLoteAcao,
  alternarSelecaoPaginaLote,
  aoClicarCheckboxItem,
  aoSelecionarCompraEntrada,
  atualizarCamposModalLote,
  confirmarAplicarLote,
  desfazerUltimoLote,
  fecharModalLoteAcao,
  limparPreviewLoteModal,
  limparSelecaoLote,
  mesclarDuplicadasSelecionadas,
  previsualizarLoteAcao,
  selecionarTodosFiltradosLote,
  sincronizarSelecaoLoteUI,
} from './estoque_lote.js';
import {
  abrirModalClassificador,
  alternarGrupoClassificador,
  alternarItemClassificador,
  aoMudarJogoClassificador,
  aplicarClassificadorPastas,
  fecharModalClassificador,
  restaurarRegrasClassificador,
  salvarRegrasClassificador,
  simularClassificadorPastas,
} from './estoque_classificador.js';
import {
  alternarSelecaoRadar,
  analisarRadarPrecos,
  aplicarReprecificacaoRadar,
  marcarTodosRadar,
  renderizarTabelaRadar,
  salvarPrecoRadar,
} from './radar_precos.js';
import {
  abrirModalConfigPrecificacao,
  abrirModalImportarLivroMyp,
  abrirPreviewPrecificacaoLote,
  alternarItemPreviewPrec,
  confirmarPrecificacaoLotePreview,
  exportarFilaCotacao,
  fecharModalConfigPrecificacao,
  fecharModalImportarLivroMyp,
  fecharModalPreviewPrec,
  importarLivroMypJson,
  lerClipboardLivroMyp,
  marcarTodosPreviewPrec,
  salvarConfigPrecificacao,
} from './precificacao.js';
import {
  adicionarItemCompraUI,
  aoAlternarGraficosFinanceiro,
  atualizarItemCompraUI,
  atualizarPreviewCompraUI,
  cancelarEdicaoCompra,
  cancelarEdicaoDespesa,
  carregarCompras,
  carregarDespesas,
  carregarFinanceiro,
  duplicarCompra,
  duplicarDespesa,
  editarCompra,
  editarDespesa,
  excluirCompra,
  excluirDespesa,
  limparMesFinanceiro,
  removerItemCompraUI,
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
  inicializarDropzoneImportacao,
  limparFilaImportacao,
  marcarDiffs,
  marcarTodosYugi,
  removerArquivoImportacao,
  renderizarPreviewYugipedia,
  trocarMatchYugipedia,
  trocarRaridadePadraoYugi,
} from './importar.js';
import {
  carregarArquivoDecklist,
  copiarFaltantesDecklist,
  copiarOrcamentoDecklist,
  criarReservaDecklist,
  cruzarListaEstoque,
  enviarDecklistParaVenda,
  filtrarResultadoDecklist,
  limparDecklist,
  trocarCandidatoDecklist,
  atualizarQtdDecklist,
} from './decklist.js';
import { abrirConsultaLigaYugioh } from './liga_ygo.js';
import {
  abrirModalMelhorEnvioConfig,
  aplicarCotacaoMelhorEnvioPdv,
  aplicarFreteCotacaoVenda,
  atualizarRastreioMelhorEnvio,
  cotarMelhorEnvioPdv,
  cotarMelhorEnvioVenda,
  enviarCarrinhoMelhorEnvio,
  fecharModalMelhorEnvioConfig,
  limparCotacaoMelhorEnvioPdv,
  renderizarBoxEnvioVenda,
  salvarConfigMelhorEnvio,
  salvarFreteVenda,
  salvarRastreioManualVenda,
} from './envios.js';
import {
  abrirModalPicking,
  aoMudarFormatoPicking,
  fecharModalPicking,
  imprimirPicking,
  renderizarPicking,
} from './picking.js';
import {
  abrirModalEditarReserva,
  ajustarItemReservaModal,
  cancelarReserva,
  carregarReservas,
  converterReservaEmVenda,
  copiarWhatsAppReserva,
  excluirReserva,
  fecharModalEditarReserva,
  prorrogarReserva,
  removerItemReservaModal,
  salvarEdicaoReserva,
} from './reservas.js';
import {
  abrirDetalheVenda,
  abrirModalImportarPedidoMyp,
  abrirSubTabVenda,
  addCarrinhoIdx,
  ajustarQtdCarrinho,
  alternarCanalVenda,
  alternarStatusVenda,
  aoTeclarBuscaVenda,
  aoTrocarClienteVenda,
  atualizarPrecoCarrinho,
  atualizarQtdCarrinho,
  atualizarResumoVenda,
  buscarCartasVenda,
  cancelarVinculoReserva,
  carregarPedidoMypNaVenda,
  carregarVendas,
  carregarVendasDebounced,
  copiarResumoWhatsApp,
  excluirVenda,
  exportarVendasCSV,
  fecharModalImportarPedidoMyp,
  fecharModalVendaDetalhe,
  lerClipboardPedidoMyp,
  limparFiltrosVendas,
  recalcularTaxaPct,
  removerItemCarrinho,
  renderCarrinho,
  salvarComoReserva,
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
    carregarFinanceiro();
  }
}

Object.assign(window, {
  abrirTab,
  abrirModalBridge,
  fecharModalBridge,
  carregarPainelBridge,
  salvarConfigBridge,
  mostrarCopiarTokenBridge,
  rotacionarTokenBridge,
  abrirItemInboxBridge,
  vincularEAbrirYugiInbox,
  descartarInboxBridge,
  criarJobBridge,
  alternarPausaJobBridge,
  abortarJobBridge,
  abrirDestinoAlertaDashboard,
  aoAlternarGraficosDashboard,
  carregarDashboard,
  irParaSemPreco,
  abrirRelatorioMensal,
  fecharRelatorioMensal,
  exportarRelatorioMensalCSV,
  carregarItensColecao,
  aoMudarJogoEstoque,
  abrirSubTabEstoque,
  analisarRadarPrecos,
  renderizarTabelaRadar,
  alternarSelecaoRadar,
  marcarTodosRadar,
  salvarPrecoRadar,
  aplicarReprecificacaoRadar,
  filtrarSemPrecoColecao,
  filtrarEstoqueDebounced,
  limparFiltrosEstoque,
  alternarPainelFiltros,
  aplicarVisaoEstoque,
  salvarVisaoAtualComoPreset,
  excluirVisaoCustom,
  abrirEstoqueComPreset,
  mudarPaginaEstoque,
  mudarPorPaginaEstoque,
  renderizarTabelaEstoque,
  ordenarEstoque,
  alterarQtd,
  salvarCampo,
  salvarPreco,
  alternarPainelPreset,
  alternarPresetSessao,
  atualizarCampoPreset,
  limparPresetSessao,
  alternarSelecaoPaginaLote,
  selecionarTodosFiltradosLote,
  limparSelecaoLote,
  mesclarDuplicadasSelecionadas,
  abrirModalLoteAcao,
  aoSelecionarCompraEntrada,
  fecharModalLoteAcao,
  atualizarCamposModalLote,
  limparPreviewLoteModal,
  previsualizarLoteAcao,
  confirmarAplicarLote,
  desfazerUltimoLote,
  abrirModalClassificador,
  aoMudarJogoClassificador,
  fecharModalClassificador,
  salvarRegrasClassificador,
  restaurarRegrasClassificador,
  simularClassificadorPastas,
  alternarGrupoClassificador,
  alternarItemClassificador,
  aplicarClassificadorPastas,
  aplicarPrecificacaoLote,
  desempatarPrecosColecao,
  exportarMYP,
  marcarSincronizado,
  abrirModalVar,
  confirmarNovaVariante,
  fecharModalVar,
  somarNaVarianteExistente,
  sugerirPrecoDesempateVar,
  verificarColisaoModalVar,
  importarLogSyncRapido,
  enviarCSV,
  limparFilaImportacao,
  removerArquivoImportacao,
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
  carregarArquivoDecklist,
  limparDecklist,
  cruzarListaEstoque,
  filtrarResultadoDecklist,
  trocarCandidatoDecklist,
  atualizarQtdDecklist,
  copiarFaltantesDecklist,
  copiarOrcamentoDecklist,
  criarReservaDecklist,
  enviarDecklistParaVenda,
  carregarReservas,
  converterReservaEmVenda,
  copiarWhatsAppReserva,
  cancelarReserva,
  excluirReserva,
  prorrogarReserva,
  abrirModalEditarReserva,
  fecharModalEditarReserva,
  ajustarItemReservaModal,
  removerItemReservaModal,
  salvarEdicaoReserva,
  abrirModalMelhorEnvioConfig,
  fecharModalMelhorEnvioConfig,
  abrirConsultaLigaYugioh,
  salvarConfigMelhorEnvio,
  renderizarBoxEnvioVenda,
  salvarFreteVenda,
  salvarRastreioManualVenda,
  cotarMelhorEnvioPdv,
  aplicarCotacaoMelhorEnvioPdv,
  limparCotacaoMelhorEnvioPdv,
  cotarMelhorEnvioVenda,
  aplicarFreteCotacaoVenda,
  enviarCarrinhoMelhorEnvio,
  atualizarRastreioMelhorEnvio,
  abrirModalPicking,
  fecharModalPicking,
  aoMudarFormatoPicking,
  renderizarPicking,
  imprimirPicking,
  cancelarVinculoReserva,
  salvarComoReserva,
  renderCarrinho,
  carregarClientes,
  verVendasDoCliente,
  abrirModalCliente,
  fecharModalCliente,
  salvarClienteModal,
  excluirCliente,
  aoTrocarClienteVenda,
  alternarCanalVenda,
  buscarCartasVenda,
  aoTeclarBuscaVenda,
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
  abrirModalImportarPedidoMyp,
  fecharModalImportarPedidoMyp,
  lerClipboardPedidoMyp,
  carregarPedidoMypNaVenda,
  fecharModalVendaDetalhe,
  alternarStatusVenda,
  salvarObsVenda,
  copiarResumoWhatsApp,
  excluirVenda,
  adicionarItemCompraUI,
  aoAlternarGraficosFinanceiro,
  atualizarItemCompraUI,
  atualizarPreviewCompraUI,
  cancelarEdicaoCompra,
  cancelarEdicaoDespesa,
  carregarFinanceiro,
  carregarCompras,
  carregarDespesas,
  duplicarCompra,
  duplicarDespesa,
  editarCompra,
  editarDespesa,
  limparMesFinanceiro,
  removerItemCompraUI,
  salvarCompra,
  excluirCompra,
  salvarDespesa,
  excluirDespesa,
  abrirModalConfigPrecificacao,
  abrirModalImportarLivroMyp,
  abrirPreviewPrecificacaoLote,
  alternarItemPreviewPrec,
  confirmarPrecificacaoLotePreview,
  exportarFilaCotacao,
  fecharModalConfigPrecificacao,
  fecharModalImportarLivroMyp,
  fecharModalPreviewPrec,
  importarLivroMypJson,
  lerClipboardLivroMyp,
  marcarTodosPreviewPrec,
  salvarConfigPrecificacao,
});

const hoje = new Date().toISOString().slice(0, 10);
['v-data', 'cp-data', 'dp-data'].forEach(id => {
  const el = document.getElementById(id);
  if (el) el.value = hoje;
});

alternarCanalVenda();
inicializarDropzoneImportacao();
inicializarGridEstoque({
  alterarQtd,
  alterarQuantidadeItem,
  salvarCampo,
  salvarPreco,
  abrirModalVar,
  abrirTab,
  abrirModalBridge,
  fecharModalBridge,
  carregarPainelBridge,
  salvarConfigBridge,
  mostrarCopiarTokenBridge,
  rotacionarTokenBridge,
  abrirItemInboxBridge,
  vincularEAbrirYugiInbox,
  descartarInboxBridge,
  criarJobBridge,
  alternarPausaJobBridge,
  abortarJobBridge,
  aoClicarCheckboxItem,
  aoRenderizarPagina: sincronizarSelecaoLoteUI,
});
inicializarFiltrosEstoque();
renderizarPresetSessao();
carregarDashboard();
carregarColecoes();
atualizarBadgesGlobais();

document.querySelectorAll('.modal-bg').forEach(bg => {
  bg.addEventListener('click', (e) => {
    if (e.target === bg) bg.style.display = 'none';
  });
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    ['modal-var', 'modal-lote-acao', 'modal-classificador', 'modal-cliente', 'modal-venda-detalhe', 'modal-importar-pedido-myp', 'modal-picking', 'modal-editar-reserva', 'modal-melhor-envio-config', 'modal-prec-preview', 'modal-prec-config', 'modal-importar-livro-myp', 'modal-bridge', 'dash-relatorio-mei'].forEach(id => {
      const el = document.getElementById(id);
      if (el && el.style.display && el.style.display !== 'none') el.style.display = 'none';
    });
    return;
  }
  if (e.key === 'f' || e.key === 'F') {
    const tag = document.activeElement?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || document.activeElement?.isContentEditable) return;
    if (!document.getElementById('tab-estoque')?.classList.contains('active')) return;
    e.preventDefault();
    alternarPainelFiltros();
    return;
  }
  if (e.key === '/') {
    const tag = document.activeElement?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || document.activeElement?.isContentEditable) return;
    e.preventDefault();
    let alvo = null;
    if (document.getElementById('tab-estoque')?.classList.contains('active')) {
      alvo = document.getElementById('est-busca');
    } else if (document.getElementById('tab-vendas')?.classList.contains('active')) {
      if (document.getElementById('vsub-nova')?.classList.contains('active')) alvo = document.getElementById('v-busca');
      else if (document.getElementById('vsub-decklist')?.classList.contains('active')) alvo = document.getElementById('dl-texto');
      else if (document.getElementById('vsub-historico')?.classList.contains('active')) alvo = document.getElementById('vf-q');
      else if (document.getElementById('vsub-clientes')?.classList.contains('active')) alvo = document.getElementById('cli-busca');
    }
    if (alvo) alvo.focus();
  }
});
