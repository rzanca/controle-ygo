import { api, comBotaoCarregando, esc, fmtBRL, fmtNumInput, parseBRL, toast } from './api.js';
import { state } from './state.js';
import { renderizarGraficoCategoriasSVG, renderizarGraficoComprasDespesasSVG } from './svg_charts.js';

const LS_FIN_GRAFICOS_KEY = 'ygo_fin_graficos_open';
let _comprasCache = [];
let _despesasCache = [];
let _itensCompraForm = [];
let _resumoGraficosCache = null;

function montarQueryCompras() {
  const p = new URLSearchParams();
  const mes = document.getElementById('fin-mes')?.value || '';
  const q = document.getElementById('fin-q')?.value.trim() || '';
  const tipo = document.getElementById('fin-tipo')?.value || '';
  const jogo = document.getElementById('fin-jogo')?.value || '';
  if (mes) p.set('mes', mes);
  if (q) p.set('q', q);
  if (tipo) p.set('tipo', tipo);
  if (jogo) p.set('jogo', jogo);
  const s = p.toString();
  return s ? `?${s}` : '';
}

function montarQueryDespesas() {
  const p = new URLSearchParams();
  const mes = document.getElementById('fin-mes')?.value || '';
  const q = document.getElementById('fin-q')?.value.trim() || '';
  const cat = document.getElementById('fin-cat')?.value || '';
  if (mes) p.set('mes', mes);
  if (q) p.set('q', q);
  if (cat) p.set('categoria', cat);
  const s = p.toString();
  return s ? `?${s}` : '';
}

export async function carregarFinanceiro() {
  await Promise.all([carregarCompras(), carregarDespesas()]);
  const det = document.getElementById('fin-graficos-opt');
  if (det) {
    let aberto = false;
    try { aberto = localStorage.getItem(LS_FIN_GRAFICOS_KEY) === '1'; } catch {}
    det.open = aberto;
    if (aberto) await carregarGraficosFinanceiro();
  }
}

export function limparMesFinanceiro() {
  const el = document.getElementById('fin-mes');
  if (el) el.value = '';
  const q = document.getElementById('fin-q');
  if (q) q.value = '';
  const j = document.getElementById('fin-jogo');
  if (j) j.value = '';
  const t = document.getElementById('fin-tipo');
  if (t) t.value = '';
  const c = document.getElementById('fin-cat');
  if (c) c.value = '';
  carregarFinanceiro();
}

function renderizarItensCompraForm() {
  const wrap = document.getElementById('cp-itens-wrap');
  const lista = document.getElementById('cp-itens-lista');
  const valInput = document.getElementById('cp-val');
  if (!wrap || !lista) return;

  if (!_itensCompraForm.length) {
    wrap.style.display = 'none';
    lista.innerHTML = '';
    if (valInput) valInput.disabled = false;
    atualizarPreviewCompraUI();
    return;
  }

  wrap.style.display = 'block';
  if (valInput) valInput.disabled = true;
  const optsCol = '<option value="">Sem coleção</option>' +
    (state.colecoesCache || []).map(c => `<option value="${c.id}">${esc(c.nome_exibicao)}</option>`).join('');

  lista.innerHTML = _itensCompraForm.map((it, idx) => `
    <div class="row" style="gap:6px;flex-wrap:wrap;">
      <select class="cp-item-col" data-idx="${idx}" onchange="atualizarItemCompraUI(${idx}, 'colecao_id', this.value)" style="min-width:140px;flex:1;">
        ${optsCol}
      </select>
      <input type="text" value="${esc(it.descricao)}" placeholder="Descrição item" style="flex:1;min-width:120px;" oninput="atualizarItemCompraUI(${idx}, 'descricao', this.value)" />
      <input type="number" min="1" value="${it.quantidade || 1}" style="width:52px;" oninput="atualizarItemCompraUI(${idx}, 'quantidade', this.value)" title="Qtd" />
      <input type="text" value="${esc(it.valorStr || '')}" placeholder="Subtotal R$" style="width:88px;text-align:right;" oninput="atualizarItemCompraUI(${idx}, 'valorStr', this.value)" />
      <button type="button" class="btn btn-red btn-sm" onclick="removerItemCompraUI(${idx})">×</button>
    </div>
  `).join('');

  lista.querySelectorAll('.cp-item-col').forEach((sel) => {
    const idx = Number(sel.dataset.idx);
    sel.value = _itensCompraForm[idx]?.colecao_id ? String(_itensCompraForm[idx].colecao_id) : '';
  });
  atualizarPreviewCompraUI();
}

export function adicionarItemCompraUI() {
  const colAtual = document.getElementById('cp-colecao')?.value || '';
  _itensCompraForm.push({
    colecao_id: colAtual ? parseInt(colAtual, 10) : null,
    descricao: '',
    quantidade: 1,
    valorStr: '',
  });
  renderizarItensCompraForm();
}

export function removerItemCompraUI(idx) {
  _itensCompraForm.splice(idx, 1);
  renderizarItensCompraForm();
}

export function atualizarItemCompraUI(idx, campo, valor) {
  if (!_itensCompraForm[idx]) return;
  if (campo === 'colecao_id') _itensCompraForm[idx].colecao_id = valor ? parseInt(valor, 10) : null;
  else if (campo === 'quantidade') _itensCompraForm[idx].quantidade = Math.max(1, parseInt(valor || '1', 10));
  else _itensCompraForm[idx][campo] = valor;
  atualizarPreviewCompraUI();
}

export function atualizarPreviewCompraUI() {
  const prevEl = document.getElementById('cp-preview-total');
  const frete = parseBRL(document.getElementById('cp-frete')?.value);
  const desc = parseBRL(document.getElementById('cp-desconto')?.value);
  if (!_itensCompraForm.length) {
    if (prevEl) prevEl.textContent = '';
    return;
  }
  const sub = _itensCompraForm.reduce((s, it) => s + parseBRL(it.valorStr), 0);
  const tot = Math.max(0, sub + frete - desc);
  const valInput = document.getElementById('cp-val');
  if (valInput) valInput.value = fmtNumInput(tot);
  if (prevEl) prevEl.textContent = `Subtotal ${fmtBRL(sub)} + Frete ${fmtBRL(frete)} - Desc ${fmtBRL(desc)} = ${fmtBRL(tot)}`;
}

export async function carregarCompras() {
  const lista = await api('/api/compras' + montarQueryCompras());
  _comprasCache = lista;
  document.getElementById('cp-lista').innerHTML = lista.map(c => {
    const itensHtml = (c.itens && c.itens.length)
      ? `<div class="muted" style="font-size:11px;margin-top:2px;">${c.itens.map(it => `${it.quantidade}x ${esc(it.descricao)}${it.colecao_nome ? ` [${esc(it.colecao_nome)}]` : ''} (${fmtBRL(it.custo_efetivo_centavos ?? it.valor_centavos)})`).join(' · ')}</div>`
      : (c.colecao_nome ? ` <span class="muted">(${esc(c.colecao_nome)})</span>` : '');
    const fornHtml = c.fornecedor ? ` <span class="badge" style="background:#1e293b;color:#94a3b8;">${esc(c.fornecedor)}</span>` : '';
    return `
      <tr>
        <td class="nowrap">${esc(c.data)}</td>
        <td><span class="badge b-blue">${esc(c.tipo)}</span> <span class="badge" style="font-size:10px;">${esc(c.jogo || 'YGO')}</span></td>
        <td>${esc(c.descricao)}${fornHtml}${itensHtml}</td>
        <td class="num">${fmtBRL(c.valor_total_centavos)}</td>
        <td class="nowrap">
          <button type="button" class="btn btn-ghost btn-sm" onclick="editarCompra(${c.id})" title="Editar">Editar</button>
          <button type="button" class="btn btn-ghost btn-sm" onclick="duplicarCompra(${c.id})" title="Duplicar">Dup</button>
          <button type="button" class="btn btn-red btn-sm" onclick="excluirCompra(${c.id})">X</button>
        </td>
      </tr>
    `;
  }).join('') || '<tr><td colspan="5" class="muted" style="text-align:center;">Nenhuma compra encontrada.</td></tr>';
  const total = lista.reduce((s, c) => s + (c.valor_total_centavos || 0), 0);
  const totalEl = document.getElementById('cp-total');
  if (totalEl) totalEl.textContent = fmtBRL(total);
}

export function editarCompra(id) {
  const c = _comprasCache.find(x => x.id === id);
  if (!c) return;
  document.getElementById('cp-edit-id').value = String(c.id);
  document.getElementById('cp-data').value = c.data || '';
  document.getElementById('cp-tipo').value = c.tipo || 'SELADO';
  document.getElementById('cp-jogo').value = c.jogo || 'YGO';
  document.getElementById('cp-colecao').value = c.colecao_id ? String(c.colecao_id) : '';
  document.getElementById('cp-desc').value = c.descricao || '';
  document.getElementById('cp-fornecedor').value = c.fornecedor || '';
  document.getElementById('cp-frete').value = fmtNumInput(c.frete_centavos || 0);
  document.getElementById('cp-desconto').value = fmtNumInput(c.desconto_centavos || 0);
  document.getElementById('cp-obs').value = c.observacao || '';
  document.getElementById('cp-val').value = fmtNumInput(c.valor_total_centavos || 0);

  _itensCompraForm = (c.itens || []).map(it => ({
    colecao_id: it.colecao_id || null,
    descricao: it.descricao || '',
    quantidade: it.quantidade || 1,
    valorStr: fmtNumInput(it.valor_centavos || 0),
  }));
  renderizarItensCompraForm();

  document.getElementById('cp-btn-salvar').textContent = 'Salvar Alteração';
  document.getElementById('cp-btn-cancelar').style.display = 'inline-block';
}

export function cancelarEdicaoCompra() {
  document.getElementById('cp-edit-id').value = '';
  document.getElementById('cp-desc').value = '';
  document.getElementById('cp-fornecedor').value = '';
  document.getElementById('cp-frete').value = '0,00';
  document.getElementById('cp-desconto').value = '0,00';
  document.getElementById('cp-obs').value = '';
  document.getElementById('cp-val').value = '';
  _itensCompraForm = [];
  renderizarItensCompraForm();
  document.getElementById('cp-btn-salvar').textContent = 'Lançar';
  document.getElementById('cp-btn-cancelar').style.display = 'none';
}

export async function salvarCompra(btn) {
  const editId = document.getElementById('cp-edit-id')?.value;
  const desc = document.getElementById('cp-desc').value.trim();
  const frete = parseBRL(document.getElementById('cp-frete')?.value);
  const desconto = parseBRL(document.getElementById('cp-desconto')?.value);
  const itensPayload = _itensCompraForm
    .filter(it => it.descricao.trim() || parseBRL(it.valorStr) > 0)
    .map(it => ({
      colecao_id: it.colecao_id || null,
      descricao: it.descricao.trim() || desc || 'Item',
      quantidade: it.quantidade || 1,
      valor_centavos: parseBRL(it.valorStr),
    }));

  const val = itensPayload.length
    ? Math.max(0, itensPayload.reduce((s, it) => s + it.valor_centavos, 0) + frete - desconto)
    : parseBRL(document.getElementById('cp-val').value);

  if (!desc || (val <= 0 && !itensPayload.length)) return toast('Informe descrição e valor.', true);

  await comBotaoCarregando(btn, async () => {
    const colVal = document.getElementById('cp-colecao').value;
    const payload = {
      data: document.getElementById('cp-data').value,
      tipo: document.getElementById('cp-tipo').value,
      jogo: document.getElementById('cp-jogo')?.value || 'YGO',
      descricao: desc,
      colecao_id: colVal ? parseInt(colVal, 10) : null,
      valor_total_centavos: val,
      fornecedor: document.getElementById('cp-fornecedor')?.value.trim() || '',
      frete_centavos: frete,
      desconto_centavos: desconto,
      observacao: document.getElementById('cp-obs')?.value.trim() || '',
      itens: itensPayload,
    };
    const url = editId ? `/api/compras/${editId}` : '/api/compras';
    const method = editId ? 'PATCH' : 'POST';
    await api(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    cancelarEdicaoCompra();
    toast(editId ? 'Compra atualizada.' : 'Compra lançada.');
    await carregarFinanceiro();
  });
}

export async function duplicarCompra(id) {
  await api(`/api/compras/${id}/duplicar`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
  toast('Compra duplicada.');
  await carregarFinanceiro();
}

export async function excluirCompra(id) {
  if (!confirm('Excluir esta compra?')) return;
  await api(`/api/compras/${id}`, { method: 'DELETE' });
  await carregarFinanceiro();
}

export async function carregarDespesas() {
  const lista = await api('/api/despesas' + montarQueryDespesas());
  _despesasCache = lista;
  document.getElementById('dp-lista').innerHTML = lista.map(d => `
    <tr>
      <td class="nowrap">${esc(d.data)}</td>
      <td><span class="badge b-amber">${esc(d.categoria)}</span></td>
      <td>${esc(d.descricao)}</td>
      <td class="num">${fmtBRL(d.valor_centavos)}</td>
      <td class="nowrap">
        <button type="button" class="btn btn-ghost btn-sm" onclick="editarDespesa(${d.id})">Editar</button>
        <button type="button" class="btn btn-ghost btn-sm" onclick="duplicarDespesa(${d.id})">Dup</button>
        <button type="button" class="btn btn-red btn-sm" onclick="excluirDespesa(${d.id})">X</button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="5" class="muted" style="text-align:center;">Nenhuma despesa encontrada.</td></tr>';
  const total = lista.reduce((s, d) => s + (d.valor_centavos || 0), 0);
  const totalEl = document.getElementById('dp-total');
  if (totalEl) totalEl.textContent = fmtBRL(total);
}

export function editarDespesa(id) {
  const d = _despesasCache.find(x => x.id === id);
  if (!d) return;
  document.getElementById('dp-edit-id').value = String(d.id);
  document.getElementById('dp-data').value = d.data || '';
  document.getElementById('dp-cat').value = d.categoria || 'OUTROS';
  document.getElementById('dp-desc').value = d.descricao || '';
  document.getElementById('dp-val').value = fmtNumInput(d.valor_centavos || 0);
  document.getElementById('dp-btn-salvar').textContent = 'Salvar Alteração';
  document.getElementById('dp-btn-cancelar').style.display = 'inline-block';
}

export function cancelarEdicaoDespesa() {
  document.getElementById('dp-edit-id').value = '';
  document.getElementById('dp-desc').value = '';
  document.getElementById('dp-val').value = '';
  document.getElementById('dp-btn-salvar').textContent = 'Lançar';
  document.getElementById('dp-btn-cancelar').style.display = 'none';
}

export async function salvarDespesa(btn) {
  const editId = document.getElementById('dp-edit-id')?.value;
  const val = parseBRL(document.getElementById('dp-val').value);
  const desc = document.getElementById('dp-desc').value.trim();
  if (!desc || val <= 0) return toast('Informe descrição e valor.', true);
  await comBotaoCarregando(btn, async () => {
    const url = editId ? `/api/despesas/${editId}` : '/api/despesas';
    const method = editId ? 'PATCH' : 'POST';
    await api(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        data: document.getElementById('dp-data').value,
        categoria: document.getElementById('dp-cat').value,
        descricao: desc,
        valor_centavos: val,
      }),
    });
    cancelarEdicaoDespesa();
    toast(editId ? 'Despesa atualizada.' : 'Despesa lançada.');
    await carregarFinanceiro();
  });
}

export async function duplicarDespesa(id) {
  await api(`/api/despesas/${id}/duplicar`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
  toast('Despesa duplicada.');
  await carregarFinanceiro();
}

export async function excluirDespesa(id) {
  if (!confirm('Excluir esta despesa?')) return;
  await api(`/api/despesas/${id}`, { method: 'DELETE' });
  await carregarFinanceiro();
}

async function carregarGraficosFinanceiro() {
  try {
    _resumoGraficosCache = await api('/api/financeiro/resumo-graficos?meses=6');
    const elM = document.getElementById('fin-svg-mensal');
    const elC = document.getElementById('fin-svg-categorias');
    if (elM) elM.innerHTML = renderizarGraficoComprasDespesasSVG(_resumoGraficosCache.serie_mensal);
    if (elC) elC.innerHTML = renderizarGraficoCategoriasSVG(_resumoGraficosCache.despesas_por_categoria);
  } catch {}
}

export async function aoAlternarGraficosFinanceiro(open) {
  try { localStorage.setItem(LS_FIN_GRAFICOS_KEY, open ? '1' : '0'); } catch {}
  if (open) await carregarGraficosFinanceiro();
}
