import { api, esc, fmtBRL, parseBRL, toast } from './api.js';

export async function carregarCompras() {
  const lista = await api('/api/compras');
  document.getElementById('cp-lista').innerHTML = lista.map(c => `
    <tr>
      <td>${c.data}</td><td><span class="badge b-blue">${c.tipo}</span></td>
      <td>${esc(c.descricao)} ${c.colecao_nome ? `<span class="muted">(${esc(c.colecao_nome)})</span>` : ''}</td>
      <td class="num">${fmtBRL(c.valor_total_centavos)}</td>
      <td><button class="btn btn-red btn-sm" onclick="excluirCompra(${c.id})">X</button></td>
    </tr>
  `).join('');
}

export async function salvarCompra() {
  const val = parseBRL(document.getElementById('cp-val').value);
  const desc = document.getElementById('cp-desc').value.trim();
  if (!desc || val <= 0) return toast('Informe descrição e valor.', true);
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
}

export async function excluirCompra(id) {
  await api(`/api/compras/${id}`, { method: 'DELETE' });
  await carregarCompras();
}

export async function carregarDespesas() {
  const lista = await api('/api/despesas');
  document.getElementById('dp-lista').innerHTML = lista.map(d => `
    <tr>
      <td>${d.data}</td><td><span class="badge b-amber">${d.categoria}</span></td>
      <td>${esc(d.descricao)}</td>
      <td class="num">${fmtBRL(d.valor_centavos)}</td>
      <td><button class="btn btn-red btn-sm" onclick="excluirDespesa(${d.id})">X</button></td>
    </tr>
  `).join('');
}

export async function salvarDespesa() {
  const val = parseBRL(document.getElementById('dp-val').value);
  const desc = document.getElementById('dp-desc').value.trim();
  if (!desc || val <= 0) return toast('Informe descrição e valor.', true);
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
}

export async function excluirDespesa(id) {
  await api(`/api/despesas/${id}`, { method: 'DELETE' });
  await carregarDespesas();
}
