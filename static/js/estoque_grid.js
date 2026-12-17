import { codigoCurto, esc, fmtBRL, fmtNumInput } from './api.js';
import { aoAlterarFiltroBusca, filtrarItensEstoque, limparTodosFiltrosEstoque } from './estoque_filtros.js';
import { abrirConsultaLigaYugioh } from './liga_ygo.js';
import { obterListaOpcoes, state } from './state.js';

let _callbacks = {};
let _debounceTimer = null;

const normBusca = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

export function infoCodigoLocal(codigo) {
  const bruto = String(codigo || '').trim();
  if (/^pokemon[_\-\s]+/i.test(bruto)) {
    return { baseSemRegiao: bruto.replace(/^pokemon[_\-\s]+/i, '').toUpperCase(), sufixo: '' };
  }
  const limpo = bruto.replace(/^yugioh[_\-\s]*/i, '').toUpperCase();
  const m = limpo.match(/^([A-Z0-9]+)-(?:(EN|PT|DE|FR|IT|ES|JP|KR|AE|SP))?([A-Z]*\d+)(?:-?([A-Z]\d*|[A-Z]+))?$/);
  return m ? { baseSemRegiao: `${m[1]}-${m[3]}`, sufixo: m[4] || '' } : { baseSemRegiao: limpo, sufixo: '' };
}

export function atualizarIndiceBuscaItem(item) {
  item._buscaNorm = normBusca(`${item.codigo} ${codigoCurto(item.codigo)} ${item.nome} ${item.raridade} ${item.observacao} ${item.idioma} ${item.colecao_nome || ''}`);
}

export function prepararIndicesBuscaEstoque(itens) {
  const basesComMercado = new Set();
  for (const x of itens) {
    x._infoCod = infoCodigoLocal(x.codigo);
    if ((x.qtd_mercado || 0) > 0 && !x._infoCod.sufixo) basesComMercado.add(`${x.colecao_id || ''}:${x._infoCod.baseSemRegiao}`);
  }
  for (const x of itens) {
    atualizarIndiceBuscaItem(x);
    x._fantasmaMyp = Boolean((x.qtd_mercado || 0) === 0 && x._infoCod.sufixo && basesComMercado.has(`${x.colecao_id || ''}:${x._infoCod.baseSemRegiao}`));
  }
}

export function filtrarEstoqueDebounced() {
  clearTimeout(_debounceTimer);
  _debounceTimer = setTimeout(() => {
    aoAlterarFiltroBusca(document.getElementById('est-busca')?.value || '');
    state.estoquePagina = 1;
    renderizarTabelaEstoque();
  }, 120);
}

export function mudarPaginaEstoque(delta) {
  const totalPaginas = Math.max(1, Math.ceil(state.estoqueFiltrados.length / state.estoquePorPagina));
  const nova = Math.min(totalPaginas, Math.max(1, state.estoquePagina + delta));
  if (nova === state.estoquePagina) return;
  state.estoquePagina = nova;
  renderizarPaginaEstoque();
  const wrap = document.getElementById('est-table-wrap');
  if (wrap) wrap.scrollTop = 0;
}

export function mudarPorPaginaEstoque(valor) {
  const n = Number(valor);
  state.estoquePorPagina = [50, 100, 200].includes(n) ? n : 100;
  localStorage.setItem('ygo_est_por_pagina', String(state.estoquePorPagina));
  state.estoquePagina = 1;
  renderizarPaginaEstoque();
}

export const limparFiltrosEstoque = () => limparTodosFiltrosEstoque();

function renderSpanReadView(item, field, valor) {
  const multi = field === 'raridade' && item.raridades_possiveis && item.raridades_possiveis.length > 1;
  const cls = multi ? 'cell-read cell-read-multi' : 'cell-read';
  const title = multi ? ` title="Possíveis: ${esc(item.raridades_possiveis.join(', '))}"` : '';
  return `<span class="${cls}" tabindex="0" data-action="edit-cell" data-field="${field}" data-id="${item.id}"${title}>${esc(String(valor || '').trim() || '—')}</span>`;
}

function montarHtmlSelectCampo(itemId, campo, chaveOpcoes, valorAtual, larguraPx) {
  const alvo = String(valorAtual || '').trim().toLowerCase();
  const opts = obterListaOpcoes(chaveOpcoes, valorAtual).map(op =>
    `<option value="${esc(op)}" ${op.toLowerCase() === alvo ? 'selected' : ''}>${esc(op)}</option>`
  ).join('');
  return `<select data-edit-field="${campo}" data-id="${itemId}" style="width:${larguraPx}px;">${opts}</select>`;
}

function montarHtmlSelectRaridade(item) {
  const daCarta = item.raridades_possiveis || [];
  const daColecao = state.opcoesColecaoAtual.raridades || [];
  const atual = item.raridade || '';
  if (!daCarta.length && !daColecao.length) {
    return `<input type="text" list="dl-raridades" data-edit-field="raridade" data-id="${item.id}" value="${esc(atual)}" style="width:165px;" />`;
  }
  const ja = new Set();
  let html = `<select data-edit-field="raridade" data-id="${item.id}" style="width:170px;${daCarta.length > 1 ? 'border-color:#3b82f6;' : ''}">`;
  if (atual && !daCarta.includes(atual) && !daColecao.includes(atual)) {
    html += `<option value="${esc(atual)}" selected>${esc(atual)}</option>`;
    ja.add(atual);
  }
  if (daCarta.length) html += `<optgroup label="Da carta (Yugipedia)">` + daCarta.map(r => { ja.add(r); return `<option value="${esc(r)}" ${r === atual ? 'selected' : ''}>${esc(r)}</option>`; }).join('') + `</optgroup>`;
  const outras = daColecao.filter(r => !ja.has(r));
  if (outras.length) html += `<optgroup label="Outras da coleção">` + outras.map(r => `<option value="${esc(r)}" ${r === atual ? 'selected' : ''}>${esc(r)}</option>`).join('') + `</optgroup>`;
  return html + `</select>`;
}

function criarLinhaEstoque(i, isGlobal) {
  const temEst = i.quantidade > 0;
  const semPreco = temEst && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0);
  const pend = i.sincronizado_myp === 0 && (temEst || i.ja_no_myp === 1);
  const sel = state.estoqueSelecionados.has(i.id);
  const tr = document.createElement('tr');
  tr.className = [temEst ? 'com-estoque' : '', semPreco ? 'sem-preco' : '', pend ? 'pendente' : '', sel ? 'tr-selected' : ''].filter(Boolean).join(' ');
  tr.dataset.id = String(i.id);

  const syncBadge = pend ? (i.quantidade === 0 ? '<span class="badge b-red">Zerar</span>' : '<span class="badge b-amber">Pend.</span>') : (i.ja_no_myp ? '<span class="badge b-green">OK</span>' : '<span class="muted">—</span>');
  const multiTag = (i.raridades_possiveis?.length > 1) ? ` <span class="badge b-blue" title="Raridades possíveis: ${esc(i.raridades_possiveis.join(', '))}">${i.raridades_possiveis.length} rars</span>` : '';
  const jogoTag = (isGlobal && i.colecao_jogo) ? ` <span class="badge ${i.colecao_jogo === 'PKM' ? 'b-amber' : 'b-blue'}" style="font-size:10px;">${esc(i.colecao_jogo)}</span>` : '';
  const colTag = (isGlobal && i.colecao_nome) ? ` <span class="badge" style="background:#1e293b;color:#94a3b8;border:1px solid #334155;">${esc(i.colecao_nome)}</span>` : '';
  const zeroOfertasTag = i._fantasmaMyp ? ` <span class="badge" style="background:#334155;color:#cbd5e1;font-size:10px;" title="0 ofertas no MYP; carta base possui ofertas">0 ofertas</span>` : '';
  const resTag = (i.qtd_reservada || 0) > 0 ? `<div style="margin-top:2px;"><span class="badge ${(i.qtd_disponivel_visual ?? 0) === 0 ? 'b-red' : 'b-amber'}" title="${i.qtd_reservada} un. em reserva(s) ativa(s)">Res: ${i.qtd_reservada}</span></div>` : '';
  const precoVal = fmtNumInput(i.preco_venda_centavos);
  const obsVal = i.observacao || '';

  tr.innerHTML = `
    <td class="sel-col"><input type="checkbox" data-action="sel-item" data-id="${i.id}" ${sel ? 'checked' : ''} /></td>
    <td class="nowrap"><code title="${esc(i.codigo)}">${esc(codigoCurto(i.codigo))}</code></td>
    <td class="carta-col">${esc(i.nome)}${jogoTag}${colTag}${multiTag}${zeroOfertasTag}</td>
    <td>${renderSpanReadView(i, 'idioma', i.idioma || 'PT')}</td>
    <td>${renderSpanReadView(i, 'qualidade', i.qualidade || 'NM - Quase nova')}</td>
    <td>${renderSpanReadView(i, 'raridade', i.raridade || '')}</td>
    <td>${renderSpanReadView(i, 'status', i.status || 'Vender')}</td>
    <td style="text-align:center;" class="nowrap">
      <div class="qty-box">
        <button type="button" class="qty-btn" data-action="qtd-menos" data-id="${i.id}">−</button>
        <input type="text" inputmode="numeric" value="${i.quantidade}" data-field="quantidade" data-id="${i.id}" data-orig="${i.quantidade}" class="qty-input ${temEst ? 'qty-pos' : 'qty-zero'}" />
        <button type="button" class="qty-btn" data-action="qtd-mais" data-id="${i.id}">+</button>
      </div>${resTag}
    </td>
    <td class="num muted">${fmtBRL(i.min_preco_centavos)}</td>
    <td class="num muted">${fmtBRL(i.med_preco_centavos)}</td>
    <td class="num"><input type="text" inputmode="decimal" class="est-preco-input" data-field="preco" data-id="${i.id}" data-orig="${esc(precoVal)}" value="${esc(precoVal)}" placeholder="${semPreco ? 'DEFINIR!' : '—'}" style="width:74px;text-align:right;${semPreco ? 'border-color:#dc2626;color:#fca5a5;' : (temEst ? 'font-weight:700;' : '')}" /></td>
    <td><input type="text" list="dl-pastas" data-field="observacao" data-id="${i.id}" data-orig="${esc(obsVal)}" value="${esc(obsVal)}" placeholder="Pasta / dano..." style="width:145px;" /></td>
    <td>${syncBadge}</td>
    <td class="nowrap">
      <button type="button" class="btn btn-ghost btn-sm" title="Adicionar outra variante desta carta" data-action="abrir-var" data-id="${i.id}">+Var</button>
      ${((i.colecao_jogo || 'YGO') !== 'PKM' && !/^pokemon_/i.test(i.codigo || '') && (temEst || (i.preco_venda_centavos || 0) >= 2000 || (i.min_preco_centavos || 0) >= 2000))
        ? `<button type="button" class="btn btn-ghost btn-sm" title="Consultar preço na LigaYugioh" data-action="consultar-liga" data-id="${i.id}">Liga</button>`
        : ''}
    </td>`;
  return tr;
}

function criarLinhaVazia() {
  const tr = document.createElement('tr');
  const total = state.itensColecaoAtual.length;
  const f = state.estoqueFiltros || {};
  const soSemP = Boolean(f.somenteSemPreco);
  const soPend = f.sync === 'pendentes';
  const outros = Boolean((f.q || '').trim() || f.somenteComEstoque || f.ocultarZeroMyp || f.pasta || f.status || f.raridades?.length || f.idiomas?.length || f.qualidades?.length || f.precoMinCentavos != null || f.precoMaxCentavos != null || f.somenteReservadas);
  let msg = 'Nenhuma carta corresponde aos filtros atuais.';
  let btnHtml = '<button type="button" class="btn btn-ghost btn-sm" data-action="limpar-filtros">Limpar filtros</button>';
  if (total === 0) {
    msg = 'Nenhuma carta cadastrada nesta coleção.';
    btnHtml = '<button type="button" class="btn btn-sm" data-action="ir-importar">Ir para Importar MYP</button>';
  } else if ((soSemP || soPend) && !outros) {
    msg = soPend && !soSemP ? 'Tudo sincronizado com o MYP ✓' : 'Tudo precificado ✓';
    btnHtml = '<button type="button" class="btn btn-ghost btn-sm" data-action="ver-completo">Ver estoque completo</button>';
  }
  tr.innerHTML = `<td colspan="14" class="est-empty-cell"><span>${msg}</span> ${btnHtml}</td>`;
  return tr;
}

function renderizarPaginacao(totalFiltrados, inicio, fim) {
  const pagEl = document.getElementById('est-paginacao');
  if (!pagEl) return;
  const totalPaginas = Math.max(1, Math.ceil(totalFiltrados / state.estoquePorPagina));
  const mostrarA = totalFiltrados === 0 ? 0 : inicio + 1;
  pagEl.innerHTML = `
    <div class="row"><span class="muted">Mostrando <strong>${mostrarA}–${fim}</strong> de <strong>${totalFiltrados}</strong> itens (total carregado: ${state.itensColecaoAtual.length})</span></div>
    <div class="row">
      <label class="muted">Por página: <select id="est-por-pagina-sel" onchange="mudarPorPaginaEstoque(this.value)">${[50, 100, 200].map(n => `<option value="${n}" ${n === state.estoquePorPagina ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
      <button type="button" class="btn btn-ghost btn-sm" onclick="mudarPaginaEstoque(-1)" ${state.estoquePagina <= 1 ? 'disabled' : ''}>« Anterior</button>
      <span class="muted">Página <strong>${state.estoquePagina}</strong> de <strong>${totalPaginas}</strong></span>
      <button type="button" class="btn btn-ghost btn-sm" onclick="mudarPaginaEstoque(1)" ${state.estoquePagina >= totalPaginas ? 'disabled' : ''}>Próxima »</button>
    </div>`;
}

export function renderizarPaginaEstoque() {
  const tbody = document.getElementById('est-tbody');
  if (!tbody) return;
  const isGlobal = document.getElementById('est-colecao')?.value === '__ALL__';
  const total = state.estoqueFiltrados.length;
  const totalPaginas = Math.max(1, Math.ceil(total / state.estoquePorPagina));
  state.estoquePagina = Math.min(totalPaginas, Math.max(1, state.estoquePagina));
  const inicio = (state.estoquePagina - 1) * state.estoquePorPagina;
  const fim = Math.min(total, inicio + state.estoquePorPagina);
  const fatia = state.estoqueFiltrados.slice(inicio, fim);

  const frag = document.createDocumentFragment();
  if (!fatia.length) frag.appendChild(criarLinhaVazia());
  else for (const item of fatia) frag.appendChild(criarLinhaEstoque(item, isGlobal));
  tbody.replaceChildren(frag);
  renderizarPaginacao(total, inicio, fim);
  _callbacks.aoRenderizarPagina?.();
}

export function renderizarTabelaEstoque(manterPagina = false) {
  const filtrados = filtrarItensEstoque(state.itensColecaoAtual);

  const { col, dir } = state.estoqueSort;
  if (col) {
    const mult = dir === 'asc' ? 1 : -1;
    filtrados.sort((a, b) => {
      if (col === 'codigo') return codigoCurto(a.codigo).localeCompare(codigoCurto(b.codigo), 'pt-BR', { numeric: true }) * mult;
      if (col === 'nome') return (a.nome || '').localeCompare(b.nome || '', 'pt-BR') * mult;
      return ((a[col] ?? -1) - (b[col] ?? -1)) * mult;
    });
  }
  document.querySelectorAll('#tab-estoque th[data-sort]').forEach(th => {
    const ind = th.querySelector('.sort-ind');
    if (ind) ind.textContent = th.dataset.sort === col ? (dir === 'asc' ? '▲' : '▼') : '';
  });

  const totalUnFiltradas = filtrados.reduce((s, x) => s + (x.quantidade > 0 ? x.quantidade : 0), 0);
  const resumoEl = document.getElementById('est-resumo-filtro');
  if (resumoEl) resumoEl.textContent = `Exibindo ${filtrados.length} de ${state.itensColecaoAtual.length} linhas (${totalUnFiltradas} un. em estoque)`;

  state.estoqueFiltrados = filtrados;
  if (!manterPagina) state.estoquePagina = 1;
  renderizarPaginaEstoque();
}

export function atualizarLinhaEstoque(id) {
  const tbody = document.getElementById('est-tbody');
  const item = state.itensColecaoAtual.find(x => x.id === id);
  const trAtual = tbody?.querySelector(`tr[data-id="${id}"]`);
  if (!item || !trAtual) return null;
  const activeField = trAtual.contains(document.activeElement) ? document.activeElement?.dataset?.field : null;
  const novaTr = criarLinhaEstoque(item, document.getElementById('est-colecao')?.value === '__ALL__');
  trAtual.replaceWith(novaTr);
  if (activeField) novaTr.querySelector(`[data-field="${activeField}"]`)?.focus();
  return novaTr;
}

function abrirEdicaoCelula(spanEl) {
  const td = spanEl.closest('td');
  const id = Number(spanEl.dataset.id);
  const field = spanEl.dataset.field;
  const item = state.itensColecaoAtual.find(x => x.id === id);
  if (!td || !item) return;
  if (field === 'idioma') td.innerHTML = montarHtmlSelectCampo(id, 'idioma', 'idiomas', item.idioma || 'PT', 58);
  else if (field === 'qualidade') td.innerHTML = montarHtmlSelectCampo(id, 'qualidade', 'qualidades', item.qualidade || 'NM - Quase nova', 132);
  else if (field === 'raridade') td.innerHTML = montarHtmlSelectRaridade(item);
  else if (field === 'status') td.innerHTML = montarHtmlSelectCampo(id, 'status', 'status', item.status || 'Vender', 78);
  td.querySelector('[data-edit-field]')?.focus();
}

function restaurarReadView(td, item, field) {
  if (!td || !item) return;
  const defaults = { idioma: 'PT', qualidade: 'NM - Quase nova', raridade: '', status: 'Vender' };
  td.innerHTML = renderSpanReadView(item, field, item[field] || defaults[field] || '');
}

export function inicializarGridEstoque(callbacks) {
  _callbacks = callbacks || {};
  const tbody = document.getElementById('est-tbody');
  if (!tbody || tbody.dataset.gridBound) return;
  tbody.dataset.gridBound = '1';

  tbody.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    const action = btn.dataset.action;
    const id = Number(btn.dataset.id);
    const td = btn.closest('td');
    if (action === 'sel-item') _callbacks.aoClicarCheckboxItem?.(id, btn.checked, e.shiftKey);
    else if (action === 'qtd-menos') _callbacks.alterarQtd?.(id, -1, td);
    else if (action === 'qtd-mais') _callbacks.alterarQtd?.(id, 1, td);
    else if (action === 'abrir-var') _callbacks.abrirModalVar?.(id);
    else if (action === 'consultar-liga') {
      const it = state.itensColecaoAtual.find(x => x.id === id);
      if (it) abrirConsultaLigaYugioh(it.nome, it.codigo);
    }
    else if (action === 'edit-cell') abrirEdicaoCelula(btn);
    else if (action === 'ir-importar') _callbacks.abrirTab?.('importar');
    else if (action === 'limpar-filtros' || action === 'ver-completo') limparFiltrosEstoque();
  });

  tbody.addEventListener('input', (e) => {
    if (e.target.dataset.field === 'quantidade') e.target.value = e.target.value.replace(/\D+/g, '');
  });

  tbody.addEventListener('change', async (e) => {
    const el = e.target;
    const id = Number(el.dataset.id);
    const td = el.closest('td');
    if (el.dataset.editField) {
      if (td) td.dataset.saving = '1';
      await _callbacks.salvarCampo?.(id, { [el.dataset.editField]: el.value }, { cellEl: td });
      return;
    }
    const field = el.dataset.field;
    if (!field || el.value === el.dataset.orig) return;
    if (field === 'quantidade') {
      const val = Math.max(0, parseInt(el.value || '0', 10) || 0);
      const ok = await (_callbacks.alterarQuantidadeItem
        ? _callbacks.alterarQuantidadeItem(id, val, td)
        : _callbacks.salvarCampo?.(id, { quantidade: val }, { cellEl: td }));
      if (ok === false) { el.value = el.dataset.orig ?? '0'; return; }
      el.value = String(val);
      el.dataset.orig = String(val);
    } else if (field === 'preco' || field === 'observacao') {
      el.dataset.orig = el.value;
      if (field === 'preco') await _callbacks.salvarPreco?.(id, el.value, { cellEl: td });
      else await _callbacks.salvarCampo?.(id, { observacao: el.value }, { cellEl: td });
    }
  });

  tbody.addEventListener('keydown', (e) => {
    const el = e.target;
    if (el.classList.contains('cell-read') && (e.key === 'Enter' || e.key === 'F2')) {
      e.preventDefault();
      abrirEdicaoCelula(el);
      return;
    }
    if (el.dataset.editField && e.key === 'Escape') {
      e.preventDefault();
      restaurarReadView(el.closest('td'), state.itensColecaoAtual.find(x => x.id === Number(el.dataset.id)), el.dataset.editField);
      return;
    }
    const field = el.dataset.field;
    if (field !== 'preco' && field !== 'observacao') return;
    if (e.key === 'Escape') {
      e.preventDefault();
      el.value = el.dataset.orig ?? '';
      el.blur();
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const id = Number(el.dataset.id);
      const td = el.closest('td');
      const inputs = [...tbody.querySelectorAll(`input[data-field="${field}"]`)];
      const alvo = e.shiftKey ? inputs[inputs.indexOf(el) - 1] : inputs[inputs.indexOf(el) + 1];
      if (el.value !== el.dataset.orig) {
        el.dataset.orig = el.value;
        if (field === 'preco') _callbacks.salvarPreco?.(id, el.value, { cellEl: td });
        else _callbacks.salvarCampo?.(id, { observacao: el.value }, { cellEl: td });
      }
      if (alvo) { alvo.focus(); alvo.select(); }
    }
  });

  tbody.addEventListener('focusout', (e) => {
    const el = e.target;
    if (!el.dataset.editField) return;
    const td = el.closest('td');
    const id = Number(el.dataset.id);
    const field = el.dataset.editField;
    requestAnimationFrame(() => {
      if (td && td.isConnected && !td.dataset.saving && !td.contains(document.activeElement)) {
        restaurarReadView(td, state.itensColecaoAtual.find(x => x.id === id), field);
      }
    });
  });
}
