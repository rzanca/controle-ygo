import { api, comBotaoCarregando, esc, fmtBRL, parseBRL, toast } from './api.js';

function obterQueryMesFin() {
  const mes = document.getElementById('fin-mes')?.value || '';
  return mes ? `?mes=${encodeURIComponent(mes)}` : '';
}

export async function carregarFinanceiro() {
  await Promise.all([carregarCompras(), carregarDespesas()]);
}

export function limparMesFinanceiro() {
  const el = document.getElementById('fin-mes');
  if (el) el.value = '';
  carregarFinanceiro();
}

export async function carregarCompras() {
  const lista = await api('/api/compras' + obterQueryMesFin());
  document.getElementById('cp-lista').innerHTML = lista.map(c => `
    <tr>
      <td>${c.data}</td><td><span class="badge b-blue">${c.tipo}</span></td>
      <td>${esc(c.descricao)} ${c.colecao_nome ? `<span class="muted">(${esc(c.colecao_nome)})</span>` : ''}</td>
      <td class="num">${fmtBRL(c.valor_total_centavos)}</td>
      <td><button class="btn btn-red btn-sm" onclick="excluirCompra(${c.id})">X</button></td>
    </tr>
  `).join('');
  const total = lista.reduce((s, c) => s + (c.valor_total_centavos || 0), 0);
  const totalEl = document.getElementById('cp-total');
  if (totalEl) totalEl.textContent = fmtBRL(total);
}

export async function salvarCompra(btn) {
  const val = parseBRL(document.getElementById('cp-val').value);
  const desc = document.getElementById('cp-desc').value.trim();
  if (!desc || val <= 0) return toast('Informe descrição e valor.', true);
  await comBotaoCarregando(btn, async () => {
    const colVal = document.getElementById('cp-colecao').value;
    await api('/api/compras', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        data: document.getElementById('cp-data').value,
        tipo: document.getElementById('cp-tipo').value,
        descricao: desc,
        colecao_id: colVal ? parseInt(colVal, 10) : null,
        valor_total_centavos: val,
      }),
    });
    document.getElementById('cp-desc').value = '';
    document.getElementById('cp-val').value = '';
    toast('Compra lançada.');
    await carregarCompras();
  });
}

export async function excluirCompra(id) {
  if (!confirm('Excluir esta compra?')) return;
  await api(`/api/compras/${id}`, { method: 'DELETE' });
  await carregarCompras();
}

export async function carregarDespesas() {
  const lista = await api('/api/despesas' + obterQueryMesFin());
  document.getElementById('dp-lista').innerHTML = lista.map(d => `
    <tr>
      <td>${d.data}</td><td><span class="badge b-amber">${d.categoria}</span></td>
      <td>${esc(d.descricao)}</td>
      <td class="num">${fmtBRL(d.valor_centavos)}</td>
      <td><button class="btn btn-red btn-sm" onclick="excluirDespesa(${d.id})">X</button></td>
    </tr>
  `).join('');
  const total = lista.reduce((s, d) => s + (d.valor_centavos || 0), 0);
  const totalEl = document.getElementById('dp-total');
  if (totalEl) totalEl.textContent = fmtBRL(total);
}

export async function salvarDespesa(btn) {
  const val = parseBRL(document.getElementById('dp-val').value);
  const desc = document.getElementById('dp-desc').value.trim();
  if (!desc || val <= 0) return toast('Informe descrição e valor.', true);
  await comBotaoCarregando(btn, async () => {
    await api('/api/despesas', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        data: document.getElementById('dp-data').value,
        categoria: document.getElementById('dp-cat').value,
        descricao: desc,
        valor_centavos: val,
      }),
    });
    document.getElementById('dp-desc').value = '';
    document.getElementById('dp-val').value = '';
    toast('Despesa lançada.');
    await carregarDespesas();
  });
}

export async function excluirDespesa(id) {
  if (!confirm('Excluir esta despesa?')) return;
  await api(`/api/despesas/${id}`, { method: 'DELETE' });
  await carregarDespesas();
}
