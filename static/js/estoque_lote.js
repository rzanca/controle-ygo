import {
  api,
  atualizarBadgesGlobais,
  carregarPastas,
  codigoCurto,
  comBotaoCarregando,
  esc,
  fmtBRL,
  parseBRL,
  toast,
} from './api.js';
import { carregarItensColecao } from './estoque.js';
import { renderizarPaginaEstoque } from './estoque_grid.js';
import { obterListaOpcoes, state } from './state.js';

let _acaoAtual = 'pasta';

const TITULOS_ACAO = {
  pasta: 'Alterar Pasta / Observação em Lote',
  atributos: 'Alterar Atributos em Lote',
  quantidade: 'Alterar Quantidade em Lote',
  reprecificar: 'Reprecificar Selecionados em Lote',
  entrada: 'Alterar Data de Entrada em Lote',
};

const CAMPO_LABEL = {
  observacao: 'Pasta/Obs',
  idioma: 'Idioma',
  qualidade: 'Qualidade',
  raridade: 'Raridade',
  status: 'Status',
  quantidade: 'Qtd',
  preco_venda_centavos: 'Preço',
  entrada_estoque_em: 'Data Entrada',
};

function obterFatiaPaginaAtual() {
  const total = state.estoqueFiltrados.length;
  const inicio = (state.estoquePagina - 1) * state.estoquePorPagina;
  const fim = Math.min(total, inicio + state.estoquePorPagina);
  return state.estoqueFiltrados.slice(inicio, fim);
}

export function sincronizarSelecaoLoteUI() {
  const fatia = obterFatiaPaginaAtual();
  let marcadosPagina = 0;
  for (const item of fatia) {
    if (state.estoqueSelecionados.has(item.id)) marcadosPagina += 1;
  }

  const checkAll = document.getElementById('est-check-all');
  if (checkAll) {
    checkAll.checked = fatia.length > 0 && marcadosPagina === fatia.length;
    checkAll.indeterminate = marcadosPagina > 0 && marcadosPagina < fatia.length;
  }

  const banner = document.getElementById('est-sel-banner');
  if (banner) {
    const totalFilt = state.estoqueFiltrados.length;
    const totalSel = state.estoqueSelecionados.size;
    if (fatia.length > 0 && marcadosPagina === fatia.length && totalFilt > fatia.length && totalSel < totalFilt) {
      banner.style.display = 'flex';
      banner.innerHTML = `<span><strong>${fatia.length}</strong> itens desta página marcados.</span> <button type="button" class="btn btn-ghost btn-sm" onclick="selecionarTodosFiltradosLote()">Selecionar todos os ${totalFilt} filtrados</button>`;
    } else if (totalSel > 0 && totalSel === totalFilt && totalFilt > fatia.length) {
      banner.style.display = 'flex';
      banner.innerHTML = `<span>Todos os <strong>${totalFilt}</strong> itens filtrados estão selecionados.</span> <button type="button" class="btn btn-ghost btn-sm" onclick="limparSelecaoLote()">Limpar seleção</button>`;
    } else {
      banner.style.display = 'none';
      banner.innerHTML = '';
    }
  }

  const bar = document.getElementById('est-batch-bar');
  const countEl = document.getElementById('est-batch-count');
  if (bar && countEl) {
    const n = state.estoqueSelecionados.size;
    bar.style.display = n > 0 ? 'flex' : 'none';
    countEl.textContent = `${n} selecionado(s)`;
  }

  const btnMesclar = document.getElementById('btn-batch-mesclar');
  if (btnMesclar) {
    let podeMesclar = false;
    if (state.estoqueSelecionados.size >= 2) {
      const catIds = new Set();
      let todosEncontrados = true;
      for (const id of state.estoqueSelecionados) {
        const it = state.itensColecaoAtual.find(x => x.id === id);
        if (!it || !it.catalogo_id) {
          todosEncontrados = false;
          break;
        }
        catIds.add(it.catalogo_id);
      }
      podeMesclar = todosEncontrados && catIds.size === 1;
    }
    btnMesclar.style.display = podeMesclar ? 'inline-flex' : 'none';
  }

  renderizarBotaoUltimoUndo();
}

export function aoClicarCheckboxItem(id, checked, shiftKey) {
  if (shiftKey && state.estoqueUltimoCheckId != null) {
    const idxA = state.estoqueFiltrados.findIndex(x => x.id === state.estoqueUltimoCheckId);
    const idxB = state.estoqueFiltrados.findIndex(x => x.id === id);
    if (idxA >= 0 && idxB >= 0) {
      const [ini, fim] = idxA <= idxB ? [idxA, idxB] : [idxB, idxA];
      for (let k = ini; k <= fim; k++) {
        const itemId = state.estoqueFiltrados[k].id;
        if (checked) state.estoqueSelecionados.add(itemId);
        else state.estoqueSelecionados.delete(itemId);
      }
      state.estoqueUltimoCheckId = id;
      renderizarPaginaEstoque();
      return;
    }
  }

  if (checked) state.estoqueSelecionados.add(id);
  else state.estoqueSelecionados.delete(id);
  state.estoqueUltimoCheckId = id;

  const tr = document.querySelector(`#est-tbody tr[data-id="${id}"]`);
  if (tr) tr.classList.toggle('tr-selected', checked);
  sincronizarSelecaoLoteUI();
}

export function alternarSelecaoPaginaLote(checked) {
  for (const item of obterFatiaPaginaAtual()) {
    if (checked) state.estoqueSelecionados.add(item.id);
    else state.estoqueSelecionados.delete(item.id);
  }
  renderizarPaginaEstoque();
}

export function selecionarTodosFiltradosLote() {
  for (const item of state.estoqueFiltrados) state.estoqueSelecionados.add(item.id);
  renderizarPaginaEstoque();
}

export function limparSelecaoLote() {
  state.estoqueSelecionados.clear();
  state.estoqueUltimoCheckId = null;
  renderizarPaginaEstoque();
}

function renderizarBotaoUltimoUndo() {
  const btn = document.getElementById('btn-desfazer-ultimo-lote');
  if (!btn) return;
  const snap = state.ultimoUndoLote;
  if (snap && snap.token) {
    btn.style.display = 'inline-flex';
    btn.title = `${snap.descricao} (${snap.criado_em || ''})`;
  } else {
    btn.style.display = 'none';
  }
}

export async function atualizarEstadoUltimoUndo() {
  try {
    const res = await api('/api/estoque/lote/ultimo-undo');
    state.ultimoUndoLote = res?.disponivel ? res.snapshot : null;
  } catch {
    state.ultimoUndoLote = null;
  }
  renderizarBotaoUltimoUndo();
}

function preencherSelectOpcional(elId, chave) {
  const el = document.getElementById(elId);
  if (!el) return;
  const lista = obterListaOpcoes(chave);
  el.innerHTML = '<option value="">(Manter atual)</option>' + lista.map(op =>
    `<option value="${esc(op)}">${esc(op)}</option>`
  ).join('');
}

export function limparPreviewLoteModal() {
  state.lotePreviewAtual = null;
  const box = document.getElementById('lote-preview-box');
  if (box) { box.style.display = 'none'; box.innerHTML = ''; }
  const btn = document.getElementById('btn-lote-confirmar');
  if (btn) btn.disabled = true;
}

export function atualizarCamposModalLote() {
  limparPreviewLoteModal();
  const modoObs = document.getElementById('lote-obs-modo')?.value;
  const obsInp = document.getElementById('lote-obs-texto');
  if (obsInp) obsInp.style.display = modoObs === 'limpar' ? 'none' : 'block';

  const modoQtd = document.getElementById('lote-qtd-modo')?.value;
  const qtdInp = document.getElementById('lote-qtd-valor');
  if (qtdInp) qtdInp.style.display = modoQtd === 'zerar' ? 'none' : 'inline-block';

  const modoRep = document.getElementById('lote-rep-modo')?.value;
  const wrapPct = document.getElementById('lote-rep-pct-wrap');
  const wrapVal = document.getElementById('lote-rep-val-wrap');
  const wrapArred = document.getElementById('lote-rep-arred-wrap');
  const ehPct = ['base_min', 'base_med', 'percentual_atual'].includes(modoRep);
  if (wrapPct) wrapPct.style.display = ehPct ? 'inline-flex' : 'none';
  if (wrapVal) wrapVal.style.display = ehPct ? 'none' : 'inline-flex';
  if (wrapArred) wrapArred.style.display = ehPct ? 'inline-flex' : 'none';
}

async function carregarComprasEntradaLote(mostrarTodas = false) {
  const sel = document.getElementById('lote-entrada-compra');
  if (!sel) return;
  const colVal = document.getElementById('est-colecao')?.value || '';
  const filtrarPorColecao = !mostrarTodas && colVal && colVal !== '__ALL__';
  const url = filtrarPorColecao
    ? `/api/compras?colecao_id=${encodeURIComponent(colVal)}`
    : '/api/compras';
  sel.innerHTML = '<option value="">Carregando compras...</option>';
  try {
    const compras = await api(url);
    const opts = ['<option value="">(Selecionar compra...)</option>'];
    for (const c of compras) {
      const data = (c.data || '').slice(0, 10);
      const label = `${data} — ${c.descricao || 'Compra'} (${fmtBRL(c.valor_total_centavos)})`;
      opts.push(`<option value="${esc(data)}">${esc(label)}</option>`);
    }
    if (filtrarPorColecao) {
      opts.push('<option value="__TODAS__">↻ Mostrar compras de todas as coleções...</option>');
    }
    sel.innerHTML = opts.join('');
  } catch {
    sel.innerHTML = '<option value="">(Erro ao carregar compras)</option>';
  }
}

export async function aoSelecionarCompraEntrada() {
  const sel = document.getElementById('lote-entrada-compra');
  const inp = document.getElementById('lote-entrada-data');
  if (!sel || !inp) return;
  if (sel.value === '__TODAS__') {
    await carregarComprasEntradaLote(true);
    return;
  }
  if (sel.value) {
    inp.value = sel.value;
  }
  limparPreviewLoteModal();
}

export function abrirModalLoteAcao(tipo) {
  if (!state.estoqueSelecionados.size) return;
  _acaoAtual = tipo;
  document.getElementById('lote-modal-titulo').textContent = TITULOS_ACAO[tipo] || 'Edição em Lote';
  document.getElementById('lote-modal-sub').textContent = `${state.estoqueSelecionados.size} item(ns) selecionado(s).`;

  ['pasta', 'atributos', 'quantidade', 'reprecificar', 'entrada'].forEach(sec => {
    const el = document.getElementById(`lote-sec-${sec}`);
    if (el) el.style.display = sec === tipo ? 'grid' : 'none';
  });

  if (tipo === 'pasta') {
    document.getElementById('lote-obs-modo').value = 'substituir';
    document.getElementById('lote-obs-texto').value = '';
  } else if (tipo === 'atributos') {
    preencherSelectOpcional('lote-attr-idioma', 'idiomas');
    preencherSelectOpcional('lote-attr-qualidade', 'qualidades');
    preencherSelectOpcional('lote-attr-status', 'status');
  } else if (tipo === 'quantidade') {
    document.getElementById('lote-qtd-modo').value = 'definir';
    document.getElementById('lote-qtd-valor').value = '1';
  } else if (tipo === 'reprecificar') {
    document.getElementById('lote-rep-modo').value = 'base_min';
    document.getElementById('lote-rep-pct').value = '0';
    document.getElementById('lote-rep-val').value = '0,00';
    document.getElementById('lote-rep-piso').value = '0,50';
    document.getElementById('lote-rep-arred').value = '10';
  } else if (tipo === 'entrada') {
    const inp = document.getElementById('lote-entrada-data');
    if (inp) inp.value = '';
    carregarComprasEntradaLote(false);
  }

  atualizarCamposModalLote();
  document.getElementById('modal-lote-acao').style.display = 'flex';
}

export function fecharModalLoteAcao() {
  document.getElementById('modal-lote-acao').style.display = 'none';
}

function montarPayloadLote() {
  const payload = { itens_ids: Array.from(state.estoqueSelecionados) };
  if (_acaoAtual === 'pasta') {
    payload.modo_observacao = document.getElementById('lote-obs-modo').value;
    payload.observacao = document.getElementById('lote-obs-texto').value;
  } else if (_acaoAtual === 'atributos') {
    const idioma = document.getElementById('lote-attr-idioma').value;
    const qualidade = document.getElementById('lote-attr-qualidade').value;
    const status = document.getElementById('lote-attr-status').value;
    if (idioma) payload.idioma = idioma;
    if (qualidade) payload.qualidade = qualidade;
    if (status) payload.status = status;
  } else if (_acaoAtual === 'quantidade') {
    payload.quantidade_modo = document.getElementById('lote-qtd-modo').value;
    payload.quantidade_valor = parseInt(document.getElementById('lote-qtd-valor').value || '0', 10) || 0;
  } else if (_acaoAtual === 'reprecificar') {
    const modo = document.getElementById('lote-rep-modo').value;
    payload.reprecificar = {
      modo,
      percentual: parseFloat(document.getElementById('lote-rep-pct').value || '0') || 0,
      valor_centavos: parseBRL(document.getElementById('lote-rep-val').value),
      piso_centavos: parseBRL(document.getElementById('lote-rep-piso').value),
      arredondamento_centavos: parseInt(document.getElementById('lote-rep-arred').value || '10', 10),
    };
  } else if (_acaoAtual === 'entrada') {
    const dataEntrada = document.getElementById('lote-entrada-data')?.value || '';
    if (dataEntrada) payload.entrada_estoque_em = dataEntrada;
  }
  return payload;
}

export async function previsualizarLoteAcao(btn) {
  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/estoque/lote/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(montarPayloadLote()),
    });
    state.lotePreviewAtual = res;

    const avisosHtml = (res.avisos || []).map(a => `<div class="warn-box" style="margin:6px 0;padding:6px 10px;">${esc(a)}</div>`).join('');
    const amostraRows = (res.amostra || []).map(it => {
      const diffs = it.mudancas.map(m =>
        `<span class="muted">${esc(CAMPO_LABEL[m.campo] || m.campo)}:</span> ${esc(m.antes)} → <strong>${esc(m.depois)}</strong>`
      ).join('<br/>');
      return `<tr><td><code>${esc(codigoCurto(it.codigo))}</code></td><td>${esc(it.nome)}</td><td>${diffs}</td></tr>`;
    }).join('');

    const box = document.getElementById('lote-preview-box');
    box.style.display = 'block';
    box.innerHTML = `
      <div class="summary-strip" style="margin-bottom:8px;">
        <span>Alterados: <strong>${res.total_afetados}</strong></span>
        <span>Sem mudança: <strong>${res.total_sem_mudanca}</strong></span>
        <span>Ficarão Pend. MYP: <strong class="text-amber">${res.ficarao_pendentes_myp}</strong></span>
        <span>Mantêm Sync intacto: <strong class="text-green">${res.mantem_sync_myp}</strong></span>
      </div>
      ${avisosHtml}
      ${amostraRows ? `<div class="table-wrap" style="max-height:220px;"><table><thead><tr><th>Código</th><th>Carta</th><th>Mudanças (amostra até 10)</th></tr></thead><tbody>${amostraRows}</tbody></table></div>` : '<div class="muted">Nenhum item sofreria alteração com os valores informados.</div>'}
    `;
    document.getElementById('btn-lote-confirmar').disabled = res.total_afetados <= 0;
  });
}

export async function confirmarAplicarLote(btn) {
  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/estoque/lote/aplicar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(montarPayloadLote()),
    });
    fecharModalLoteAcao();
    if (!res.total_afetados) {
      toast('Nenhuma alteração aplicada.');
      return;
    }

    await carregarItensColecao({ manterPagina: true, manterScroll: true });
    atualizarBadgesGlobais();
    carregarPastas();
    exibirFeedbackUndoLote(res);
    const extraDesempate = res.desempatados > 0
      ? ` (${res.desempatados} item(ns) irmão(s) receberam +R$ 0,01 automático para evitar bloqueio no MYP)`
      : '';
    toast(`Lote aplicado em ${res.total_afetados} item(ns).${extraDesempate}`);
  });
}

export async function mesclarDuplicadasSelecionadas(btn) {
  const ids = Array.from(state.estoqueSelecionados);
  if (ids.length < 2) {
    toast('Selecione ao menos 2 linhas da mesma carta para mesclar.', true);
    return;
  }
  const itens = ids.map(id => state.itensColecaoAtual.find(x => x.id === id)).filter(Boolean);
  const catIds = new Set(itens.map(x => x.catalogo_id));
  if (itens.length !== ids.length || catIds.size !== 1) {
    toast('Todas as linhas selecionadas devem pertencer à mesma carta.', true);
    return;
  }

  const nomeCarta = `${codigoCurto(itens[0].codigo)} — ${itens[0].nome}`;
  const qtdTotal = itens.reduce((s, it) => s + Math.max(0, it.quantidade || 0), 0);
  if (!confirm(`Mesclar ${ids.length} linhas de "${nomeCarta}"?\n\nAs quantidades serão somadas (total: ${qtdTotal}), pastas distintas serão unidas com " | " e os anúncios extras serão removidos ou zerados para o MYP.`)) {
    return;
  }

  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/estoque/mesclar-duplicadas', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ itens_ids: ids }),
    });
    state.estoqueSelecionados.clear();
    state.estoqueUltimoCheckId = null;
    await carregarItensColecao({ manterPagina: true, manterScroll: true });
    atualizarBadgesGlobais();
    carregarPastas();
    toast(`Linhas mescladas! Qtd final: ${res.quantidade_final}. Removidas: ${res.removidos}, zerar no MYP: ${res.marcados_zerar_myp}.`);
  });
}

export function exibirFeedbackUndoLote(res) {
  if (!res || !res.undo_token) return;
  state.ultimoUndoLote = {
    token: res.undo_token,
    descricao: res.descricao,
    total_itens: res.total_afetados,
  };
  renderizarBotaoUltimoUndo();
  const fb = document.getElementById('est-lote-feedback');
  if (fb) {
    fb.style.display = 'flex';
    fb.innerHTML = `
      <span><strong>${esc(res.descricao)}</strong> — ${res.ficarao_pendentes_myp} pendente(s) MYP, ${res.mantem_sync_myp} com sync intacto.</span>
      <div class="row">
        <button type="button" class="btn btn-amber btn-sm" onclick="desfazerUltimoLote('${esc(res.undo_token)}')">Desfazer</button>
        <button type="button" class="btn btn-ghost btn-sm" onclick="document.getElementById('est-lote-feedback').style.display='none'">Fechar</button>
      </div>
    `;
  }
}

export async function desfazerUltimoLote(tokenOpt = null, ignorarConflitos = false) {
  const token = tokenOpt || state.ultimoUndoLote?.token;
  if (!token) return;
  const resp = await fetch('/api/estoque/lote/desfazer', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token, ignorar_conflitos: ignorarConflitos }),
  });

  if (resp.status === 409) {
    const data = await resp.json().catch(() => ({}));
    const qtdConf = data.conflitos?.length || 1;
    if (confirm(`${qtdConf} item(ns) foram editados manualmente após o lote. Deseja sobrescrever e desfazer mesmo assim?`)) {
      await desfazerUltimoLote(token, true);
    }
    return;
  }

  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    toast(err.detail || `Erro HTTP ${resp.status}`, true);
    await atualizarEstadoUltimoUndo();
    return;
  }

  const data = await resp.json();
  const fb = document.getElementById('est-lote-feedback');
  if (fb) fb.style.display = 'none';
  await carregarItensColecao({ manterPagina: true, manterScroll: true });
  atualizarBadgesGlobais();
  carregarPastas();
  toast(`Lote desfeito (${data.restaurados} item(ns) restaurado(s)).`);
}
