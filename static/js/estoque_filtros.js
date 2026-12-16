import { esc, fmtBRL, parseBRL } from './api.js';
import { renderizarTabelaEstoque } from './estoque_grid.js';
import { state } from './state.js';

const PRESETS_STORAGE_KEY = 'ygo_filtros_presets_v1';

export const VISOES_NATIVAS = [
  { id: 'tudo', nome: 'Tudo', filtros: {} },
  { id: 'pendentes', nome: 'Pend. MYP', filtros: { sync: 'pendentes' } },
  { id: 'sem_preco', nome: 'Sem Preço', filtros: { somenteComEstoque: true, somenteSemPreco: true } },
  { id: 'sem_pasta', nome: 'Sem Pasta', filtros: { somenteComEstoque: true, pasta: '__SEM_PASTA__' } },
  { id: 'bulk', nome: 'Bulk ≤ R$2', filtros: { somenteComEstoque: true, precoMinCentavos: 1, precoMaxCentavos: 200 } },
  { id: 'alto_valor', nome: 'Alto ≥ R$30', filtros: { somenteComEstoque: true, precoMinCentavos: 3000 } },
];

export function criarFiltrosPadrao() {
  return {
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
  };
}

function clonarFiltros(origem = {}) {
  const base = criarFiltrosPadrao();
  return {
    ...base,
    ...origem,
    raridades: Array.isArray(origem.raridades) ? [...origem.raridades] : [],
    idiomas: Array.isArray(origem.idiomas) ? [...origem.idiomas] : [],
    qualidades: Array.isArray(origem.qualidades) ? [...origem.qualidades] : [],
  };
}

function normTexto(s) {
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}

function carregarVisoesCustom() {
  try {
    const raw = localStorage.getItem(PRESETS_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!parsed || parsed.schemaVersion !== 1 || !Array.isArray(parsed.visoes)) return [];
    return parsed.visoes
      .filter(v => v && typeof v.id === 'string' && typeof v.nome === 'string' && v.filtros && typeof v.filtros === 'object')
      .map(v => ({ id: v.id, nome: v.nome.trim().slice(0, 32) || 'Visão', filtros: clonarFiltros(v.filtros) }));
  } catch {
    return [];
  }
}

function salvarVisoesCustom() {
  try {
    localStorage.setItem(PRESETS_STORAGE_KEY, JSON.stringify({
      schemaVersion: 1,
      visoes: state.estoqueVisoesCustom,
    }));
  } catch {
    // ignore storage quota errors
  }
}

export function filtrarItensEstoque(itens) {
  const f = state.estoqueFiltros || criarFiltrosPadrao();
  const q = normTexto((f.q || '').trim());
  const temPrecoLim = f.precoMinCentavos != null || f.precoMaxCentavos != null;

  return (itens || []).filter(i => {
    if (f.somenteComEstoque && !(i.quantidade > 0)) return false;
    if (f.somenteSemPreco && !(i.quantidade > 0 && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0))) return false;
    if (f.sync === 'pendentes' && !(i.sincronizado_myp === 0 && (i.quantidade > 0 || i.ja_no_myp === 1))) return false;
    if (f.sync === 'sincronizados' && i.sincronizado_myp !== 1) return false;
    const obs = (i.observacao || '').trim();
    if (f.pasta === '__SEM_PASTA__' && obs) return false;
    if (f.pasta && f.pasta !== '__SEM_PASTA__' && obs !== f.pasta) return false;
    if (f.status && (i.status || '') !== f.status) return false;
    if (f.raridades.length && !f.raridades.includes(i.raridade || '')) return false;
    if (f.idiomas.length && !f.idiomas.includes(i.idioma || '')) return false;
    if (f.qualidades.length && !f.qualidades.includes(i.qualidade || '')) return false;
    if (temPrecoLim) {
      const p = i.preco_venda_centavos;
      if (p == null || p <= 0) return false;
      if (f.precoMinCentavos != null && p < f.precoMinCentavos) return false;
      if (f.precoMaxCentavos != null && p > f.precoMaxCentavos) return false;
    }
    if (f.somenteReservadas && !((i.qtd_reservada || 0) > 0)) return false;
    if (f.ocultarZeroMyp && (i.qtd_mercado || 0) === 0 && (i.quantidade || 0) === 0 && !i.ja_no_myp) return false;
    if (q && !(i._buscaNorm || '').includes(q)) return false;
    return true;
  });
}

function coletarDistintos(itens, campo) {
  const set = new Set();
  for (const i of itens) {
    const val = String(i[campo] || '').trim();
    if (val) set.add(val);
  }
  return [...set].sort((a, b) => a.localeCompare(b, 'pt-BR'));
}

function renderizarGrupoCheckboxes(elId, facetKey, opcoes) {
  const el = document.getElementById(elId);
  if (!el) return;
  const selecionados = state.estoqueFiltros[facetKey] || [];
  const todos = [...new Set([...opcoes, ...selecionados])];
  if (!todos.length) {
    el.innerHTML = '<span class="muted" style="font-size:11px;">Nenhum valor</span>';
    return;
  }
  el.innerHTML = todos.map(op => {
    const chk = selecionados.includes(op) ? 'checked' : '';
    return `<label class="flt-pill-chk"><input type="checkbox" data-facet="${facetKey}" value="${esc(op)}" ${chk} /> ${esc(op)}</label>`;
  }).join('');
}

export function atualizarOpcoesPainelFiltros() {
  const itens = state.itensColecaoAtual || [];
  const pastas = coletarDistintos(itens, 'observacao');
  const selPasta = document.getElementById('flt-pasta');
  if (selPasta) {
    const atual = state.estoqueFiltros.pasta || '';
    const lista = (atual && atual !== '__SEM_PASTA__' && !pastas.includes(atual)) ? [atual, ...pastas] : pastas;
    selPasta.innerHTML = '<option value="">Todas</option><option value="__SEM_PASTA__">Sem pasta definida</option>'
      + lista.map(p => `<option value="${esc(p)}">${esc(p)}</option>`).join('');
    selPasta.value = atual;
  }
  renderizarGrupoCheckboxes('flt-raridades-grupo', 'raridades', coletarDistintos(itens, 'raridade'));
  renderizarGrupoCheckboxes('flt-idiomas-grupo', 'idiomas', coletarDistintos(itens, 'idioma'));
  renderizarGrupoCheckboxes('flt-qualidades-grupo', 'qualidades', coletarDistintos(itens, 'qualidade'));
}

function sincronizarInputsFiltros(skipFocusPreco = false) {
  const f = state.estoqueFiltros;
  const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = v; };
  const setChk = (id, v) => { const el = document.getElementById(id); if (el) el.checked = Boolean(v); };

  setVal('est-busca', f.q || '');
  setVal('flt-pasta', f.pasta || '');
  setVal('flt-status', f.status || '');
  setVal('flt-sync', f.sync || 'todos');
  setChk('flt-com-estoque', f.somenteComEstoque);
  setChk('flt-sem-preco', f.somenteSemPreco);
  setChk('flt-reservadas', f.somenteReservadas);
  setChk('flt-ocultar-zero-myp', f.ocultarZeroMyp);

  const fmtPreco = (c) => (c != null ? (c / 100).toFixed(2).replace('.', ',') : '');
  const pMinEl = document.getElementById('flt-preco-min');
  const pMaxEl = document.getElementById('flt-preco-max');
  if (pMinEl && (!skipFocusPreco || document.activeElement !== pMinEl)) pMinEl.value = fmtPreco(f.precoMinCentavos);
  if (pMaxEl && (!skipFocusPreco || document.activeElement !== pMaxEl)) pMaxEl.value = fmtPreco(f.precoMaxCentavos);

  document.querySelectorAll('#est-filtros-panel input[data-facet]').forEach(chk => {
    const arr = f[chk.dataset.facet] || [];
    chk.checked = arr.includes(chk.value);
  });
}

function renderizarBarraVisoes() {
  const bar = document.getElementById('est-visoes-bar');
  if (!bar) return;
  const nativasHtml = VISOES_NATIVAS.map(v =>
    `<button type="button" class="visao-pill ${state.estoqueVisaoAtiva === v.id ? 'active' : ''}" data-visao="${esc(v.id)}">${esc(v.nome)}</button>`
  ).join('');
  const customHtml = (state.estoqueVisoesCustom || []).map(v =>
    `<span class="visao-pill-wrap"><button type="button" class="visao-pill ${state.estoqueVisaoAtiva === v.id ? 'active' : ''}" data-visao="${esc(v.id)}">${esc(v.nome)}</button><button type="button" class="visao-del" data-del-visao="${esc(v.id)}" title="Excluir visão">×</button></span>`
  ).join('');
  bar.innerHTML = `<span class="muted" style="font-size:11px;">Visões:</span>${nativasHtml}${customHtml}<button type="button" class="visao-pill visao-add" data-acao-visao="salvar">+ Salvar visão</button>`;
}

function montarListaChips() {
  const f = state.estoqueFiltros;
  const chips = [];
  if (f.q) chips.push({ key: 'q', val: '', label: `Busca: "${f.q}"` });
  if (f.somenteComEstoque) chips.push({ key: 'somenteComEstoque', val: '', label: 'Só com estoque', faceta: true });
  if (f.somenteSemPreco) chips.push({ key: 'somenteSemPreco', val: '', label: 'Só sem preço', faceta: true });
  if (f.sync && f.sync !== 'todos') chips.push({ key: 'sync', val: '', label: `Sync: ${f.sync === 'pendentes' ? 'Pendentes' : 'Sincronizados'}`, faceta: true });
  if (f.pasta) chips.push({ key: 'pasta', val: '', label: `Pasta: ${f.pasta === '__SEM_PASTA__' ? 'Sem pasta' : f.pasta}`, faceta: true });
  if (f.status) chips.push({ key: 'status', val: '', label: `Status: ${f.status}`, faceta: true });
  if (f.precoMinCentavos != null || f.precoMaxCentavos != null) {
    const txt = (f.precoMinCentavos != null && f.precoMaxCentavos != null)
      ? `${fmtBRL(f.precoMinCentavos)} – ${fmtBRL(f.precoMaxCentavos)}`
      : (f.precoMinCentavos != null ? `≥ ${fmtBRL(f.precoMinCentavos)}` : `≤ ${fmtBRL(f.precoMaxCentavos)}`);
    chips.push({ key: 'preco', val: '', label: `Preço: ${txt}`, faceta: true });
  }
  if (f.somenteReservadas) chips.push({ key: 'somenteReservadas', val: '', label: 'Só reservadas', faceta: true });
  if (f.ocultarZeroMyp) chips.push({ key: 'ocultarZeroMyp', val: '', label: 'Ocultar 0 ofertas MYP', faceta: true });
  for (const r of f.raridades) chips.push({ key: 'raridades', val: r, label: `Raridade: ${r}`, faceta: true });
  for (const id of f.idiomas) chips.push({ key: 'idiomas', val: id, label: `Idioma: ${id}`, faceta: true });
  for (const q of f.qualidades) chips.push({ key: 'qualidades', val: q, label: `Qualidade: ${q}`, faceta: true });
  return chips;
}

function renderizarChipsEBadge() {
  const chips = montarListaChips();
  const qtdFacetas = chips.filter(c => c.faceta).length;
  const btnToggle = document.getElementById('btn-filtros-toggle');
  if (btnToggle) {
    btnToggle.textContent = qtdFacetas > 0 ? `Filtros (${qtdFacetas}) ▾` : 'Filtros ▾';
    btnToggle.classList.toggle('has-active', qtdFacetas > 0);
  }
  const bar = document.getElementById('est-chips-ativos');
  if (!bar) return;
  if (!chips.length) {
    bar.style.display = 'none';
    bar.innerHTML = '';
    return;
  }
  const chipsHtml = chips.map(c =>
    `<button type="button" class="flt-chip" data-chip-key="${esc(c.key)}" data-chip-val="${esc(c.val)}">${esc(c.label)} ×</button>`
  ).join('');
  const limparHtml = chips.length >= 2 ? '<button type="button" class="btn btn-ghost btn-sm" data-chip-key="__ALL__">Limpar tudo</button>' : '';
  bar.innerHTML = `<span class="muted" style="font-size:11px;">Filtros ativos:</span>${chipsHtml}${limparHtml}`;
  bar.style.display = 'flex';
}

function sincronizarHashFiltros() {
  const f = state.estoqueFiltros;
  const p = new URLSearchParams();
  if (f.q) p.set('q', f.q);
  if (f.somenteComEstoque) p.set('est', '1');
  if (f.somenteSemPreco) p.set('sp', '1');
  if (f.sync !== 'todos') p.set('sync', f.sync);
  if (f.pasta) p.set('pasta', f.pasta);
  if (f.status) p.set('status', f.status);
  if (f.raridades.length) p.set('rar', f.raridades.join('|'));
  if (f.idiomas.length) p.set('idi', f.idiomas.join('|'));
  if (f.qualidades.length) p.set('qua', f.qualidades.join('|'));
  if (f.precoMinCentavos != null) p.set('pmin', String(f.precoMinCentavos));
  if (f.precoMaxCentavos != null) p.set('pmax', String(f.precoMaxCentavos));
  if (f.somenteReservadas) p.set('res', '1');
  if (f.ocultarZeroMyp) p.set('oz', '1');
  if (state.estoqueVisaoAtiva && state.estoqueVisaoAtiva !== 'tudo') p.set('visao', state.estoqueVisaoAtiva);

  const qs = p.toString();
  if (qs) history.replaceState(null, '', '#estoque?' + qs);
  else if (location.hash.startsWith('#estoque')) history.replaceState(null, '', location.pathname + location.search);
}

function restaurarFiltrosDoHash() {
  if (!location.hash.startsWith('#estoque?')) return false;
  const p = new URLSearchParams(location.hash.slice('#estoque?'.length));
  const f = criarFiltrosPadrao();
  f.q = p.get('q') || '';
  f.somenteComEstoque = p.get('est') === '1';
  f.somenteSemPreco = p.get('sp') === '1';
  const sync = p.get('sync');
  if (sync === 'pendentes' || sync === 'sincronizados') f.sync = sync;
  f.pasta = p.get('pasta') || '';
  f.status = p.get('status') || '';
  if (p.get('rar')) f.raridades = p.get('rar').split('|').filter(Boolean);
  if (p.get('idi')) f.idiomas = p.get('idi').split('|').filter(Boolean);
  if (p.get('qua')) f.qualidades = p.get('qua').split('|').filter(Boolean);
  if (p.get('pmin') && !Number.isNaN(Number(p.get('pmin')))) f.precoMinCentavos = Number(p.get('pmin'));
  if (p.get('pmax') && !Number.isNaN(Number(p.get('pmax')))) f.precoMaxCentavos = Number(p.get('pmax'));
  f.somenteReservadas = p.get('res') === '1';
  f.ocultarZeroMyp = p.get('oz') === '1';
  state.estoqueFiltros = f;
  state.estoqueVisaoAtiva = p.get('visao') || null;
  return true;
}

function aplicarAtualizacaoFiltros({ skipFocusPreco = false, renderizar = true } = {}) {
  sincronizarInputsFiltros(skipFocusPreco);
  renderizarBarraVisoes();
  renderizarChipsEBadge();
  sincronizarHashFiltros();
  if (renderizar) {
    state.estoquePagina = 1;
    renderizarTabelaEstoque();
  }
}

export function alternarPainelFiltros() {
  const panel = document.getElementById('est-filtros-panel');
  if (!panel) return;
  panel.style.display = panel.style.display === 'none' ? 'block' : 'none';
}

export function aoAlterarFiltroBusca(valor) {
  state.estoqueFiltros.q = String(valor || '');
  state.estoqueVisaoAtiva = null;
  renderizarBarraVisoes();
  renderizarChipsEBadge();
  sincronizarHashFiltros();
}

export function aoAlterarFiltroPainel() {
  const f = state.estoqueFiltros;
  f.pasta = document.getElementById('flt-pasta')?.value || '';
  f.status = document.getElementById('flt-status')?.value || '';
  f.sync = document.getElementById('flt-sync')?.value || 'todos';
  f.somenteComEstoque = Boolean(document.getElementById('flt-com-estoque')?.checked);
  f.somenteSemPreco = Boolean(document.getElementById('flt-sem-preco')?.checked);
  f.somenteReservadas = Boolean(document.getElementById('flt-reservadas')?.checked);
  f.ocultarZeroMyp = Boolean(document.getElementById('flt-ocultar-zero-myp')?.checked);

  const pMinStr = (document.getElementById('flt-preco-min')?.value || '').trim();
  const pMaxStr = (document.getElementById('flt-preco-max')?.value || '').trim();
  f.precoMinCentavos = pMinStr ? parseBRL(pMinStr) : null;
  f.precoMaxCentavos = pMaxStr ? parseBRL(pMaxStr) : null;

  f.raridades = [...document.querySelectorAll('#flt-raridades-grupo input[data-facet="raridades"]:checked')].map(el => el.value);
  f.idiomas = [...document.querySelectorAll('#flt-idiomas-grupo input[data-facet="idiomas"]:checked')].map(el => el.value);
  f.qualidades = [...document.querySelectorAll('#flt-qualidades-grupo input[data-facet="qualidades"]:checked')].map(el => el.value);

  state.estoqueVisaoAtiva = null;
  aplicarAtualizacaoFiltros({ skipFocusPreco: true });
}

export function aplicarVisaoEstoque(visaoId, opts = {}) {
  const { renderizar = true } = opts;
  const visao = VISOES_NATIVAS.find(v => v.id === visaoId) || state.estoqueVisoesCustom.find(v => v.id === visaoId);
  if (!visao) return;
  state.estoqueFiltros = clonarFiltros(visao.filtros);
  state.estoqueVisaoAtiva = visao.id;
  aplicarAtualizacaoFiltros({ renderizar });
}

export function limparTodosFiltrosEstoque() {
  aplicarVisaoEstoque('tudo');
}

export function salvarVisaoAtualComoPreset() {
  const nome = prompt('Nome da visão salva (ex: Foil sem pasta):');
  if (!nome || !nome.trim()) return;
  const id = 'custom_' + Date.now();
  state.estoqueVisoesCustom.push({ id, nome: nome.trim().slice(0, 32), filtros: clonarFiltros(state.estoqueFiltros) });
  state.estoqueVisaoAtiva = id;
  salvarVisoesCustom();
  renderizarBarraVisoes();
}

export function excluirVisaoCustom(id, ev) {
  if (ev) ev.stopPropagation();
  state.estoqueVisoesCustom = state.estoqueVisoesCustom.filter(v => v.id !== id);
  if (state.estoqueVisaoAtiva === id) state.estoqueVisaoAtiva = null;
  salvarVisoesCustom();
  renderizarBarraVisoes();
}

export function abrirEstoqueComPreset(presetId, opts = {}) {
  const { forcarGlobal = false } = opts;
  const selCol = document.getElementById('est-colecao');
  const trocouCol = Boolean(forcarGlobal && selCol && selCol.value !== '__ALL__');
  if (forcarGlobal && selCol) selCol.value = '__ALL__';
  aplicarVisaoEstoque(presetId, { renderizar: false });
  const tabEst = document.getElementById('tab-estoque');
  if (!tabEst?.classList.contains('active') && window.abrirTab) {
    window.abrirTab('estoque', document.querySelectorAll('.nav button')[1]);
  } else if (trocouCol && window.carregarItensColecao) {
    window.carregarItensColecao();
  } else {
    renderizarTabelaEstoque();
  }
}

export function inicializarFiltrosEstoque() {
  state.estoqueVisoesCustom = carregarVisoesCustom();
  restaurarFiltrosDoHash();

  const barVisoes = document.getElementById('est-visoes-bar');
  if (barVisoes && !barVisoes.dataset.bound) {
    barVisoes.dataset.bound = '1';
    barVisoes.addEventListener('click', (e) => {
      const delBtn = e.target.closest('[data-del-visao]');
      if (delBtn) return excluirVisaoCustom(delBtn.dataset.delVisao, e);
      const visBtn = e.target.closest('[data-visao]');
      if (visBtn) return aplicarVisaoEstoque(visBtn.dataset.visao);
      if (e.target.closest('[data-acao-visao="salvar"]')) salvarVisaoAtualComoPreset();
    });
  }

  const barChips = document.getElementById('est-chips-ativos');
  if (barChips && !barChips.dataset.bound) {
    barChips.dataset.bound = '1';
    barChips.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-chip-key]');
      if (!btn) return;
      const key = btn.dataset.chipKey;
      const val = btn.dataset.chipVal;
      if (key === '__ALL__') return limparTodosFiltrosEstoque();
      const f = state.estoqueFiltros;
      if (key === 'q') f.q = '';
      else if (key === 'preco') { f.precoMinCentavos = null; f.precoMaxCentavos = null; }
      else if (key === 'sync') f.sync = 'todos';
      else if (key === 'pasta' || key === 'status') f[key] = '';
      else if (Array.isArray(f[key])) f[key] = f[key].filter(x => x !== val);
      else f[key] = false;
      state.estoqueVisaoAtiva = null;
      aplicarAtualizacaoFiltros();
    });
  }

  const panel = document.getElementById('est-filtros-panel');
  if (panel && !panel.dataset.bound) {
    panel.dataset.bound = '1';
    panel.addEventListener('change', () => aoAlterarFiltroPainel());
  }

  aplicarAtualizacaoFiltros({ renderizar: false });
}
