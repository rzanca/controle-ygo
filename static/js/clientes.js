import { api, esc, fmtBRL, toast } from './api.js';
import { state } from './state.js';

export async function carregarClientes() {
  const q = document.getElementById('cli-busca')?.value.trim() || '';
  state.clientesCache = await api('/api/clientes' + (q ? `?q=${encodeURIComponent(q)}` : ''));
  atualizarSelectsClientes();
  renderizarTabelaClientes();
}

export function atualizarSelectsClientes() {
  const selNova = document.getElementById('v-cliente-id');
  const selFiltro = document.getElementById('vf-cliente');
  const opts = state.clientesCache.map(c =>
    `<option value="${c.id}">${esc(c.nome)}${c.apelido_myp ? ` (${esc(c.apelido_myp)})` : ''}</option>`
  ).join('');

  if (selNova) {
    const valAtual = selNova.value;
    selNova.innerHTML = '<option value="">-- Cliente avulso / digitar nome --</option>' + opts;
    if (valAtual && state.clientesCache.some(c => String(c.id) === valAtual)) selNova.value = valAtual;
    if (window.aoTrocarClienteVenda) window.aoTrocarClienteVenda();
  }
  if (selFiltro) {
    const valF = selFiltro.value;
    selFiltro.innerHTML = '<option value="">Todos os clientes</option>' + opts;
    if (valF && state.clientesCache.some(c => String(c.id) === valF)) selFiltro.value = valF;
  }
}

export function renderizarTabelaClientes() {
  const tbody = document.getElementById('cli-tbody');
  if (!tbody) return;
  tbody.innerHTML = state.clientesCache.map(c => `
    <tr>
      <td><strong>${esc(c.nome)}</strong></td>
      <td class="muted">${esc(c.apelido_myp || '—')}</td>
      <td>${esc(c.whatsapp || '—')}</td>
      <td>${esc(c.cidade || '—')}</td>
      <td class="num">${c.qtd_compras}</td>
      <td class="num text-green">${fmtBRL(c.total_comprado_centavos)}</td>
      <td class="num">${c.total_pendente_centavos > 0 ? `<span class="badge b-amber">${fmtBRL(c.total_pendente_centavos)}</span>` : '<span class="muted">R$ 0,00</span>'}</td>
      <td class="nowrap muted">${esc(c.ultima_compra || '—')}</td>
      <td class="muted" style="max-width:200px;">${esc(c.observacao || '')}</td>
      <td class="nowrap">
        <button class="btn btn-ghost btn-sm" onclick="verVendasDoCliente(${c.id})">Vendas</button>
        <button class="btn btn-ghost btn-sm" onclick="abrirModalCliente(${c.id}, false)">Editar</button>
        <button class="btn btn-red btn-sm" onclick="excluirCliente(${c.id})">X</button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="10" class="muted">Nenhum cliente cadastrado ainda.</td></tr>';
}

export function verVendasDoCliente(clienteId) {
  document.getElementById('vf-cliente').value = String(clienteId);
  window.abrirSubTabVenda('historico', document.getElementById('subbtn-historico'));
}

export function abrirModalCliente(clienteId, selecionarNaVenda = false) {
  state.selecionarClienteAposSalvar = selecionarNaVenda;
  const cli = clienteId ? state.clientesCache.find(c => c.id === clienteId) : null;
  document.getElementById('mc-titulo').textContent = cli ? 'Editar Cliente' : 'Novo Cliente';
  document.getElementById('mc-id').value = cli ? cli.id : '';
    document.getElementById('mc-nome').value = cli ? cli.nome : (selecionarNaVenda ? (document.getElementById('v-comprador').value.trim() || state.compradorSugeridoMyp?.nome || '') : '');
  document.getElementById('mc-apelido').value = cli ? (cli.apelido_myp || '') : (selecionarNaVenda ? (state.compradorSugeridoMyp?.apelido_myp || '') : '');
  document.getElementById('mc-whats').value = cli ? (cli.whatsapp || '') : '';
  document.getElementById('mc-cidade').value = cli ? (cli.cidade || '') : (selecionarNaVenda ? (state.compradorSugeridoMyp?.cidade || '') : '');
  document.getElementById('mc-obs').value = cli ? (cli.observacao || '') : '';
  const sug = selecionarNaVenda ? (state.compradorSugeridoMyp || {}) : {};
  document.getElementById('mc-cpf').value = cli ? (cli.cpf || '') : (sug.cpf || '');
  document.getElementById('mc-email').value = cli ? (cli.email || '') : (sug.email || '');
  document.getElementById('mc-cep').value = cli ? (cli.cep || '') : (sug.cep || '');
  document.getElementById('mc-logradouro').value = cli ? (cli.logradouro || '') : (sug.logradouro || '');
  document.getElementById('mc-numero').value = cli ? (cli.numero || '') : (sug.numero || '');
  document.getElementById('mc-complemento').value = cli ? (cli.complemento || '') : (sug.complemento || '');
  document.getElementById('mc-bairro').value = cli ? (cli.bairro || '') : (sug.bairro || '');
  document.getElementById('mc-uf').value = cli ? (cli.uf || '') : (sug.uf || '');
  const det = document.getElementById('mc-envio-details');
  if (det) det.open = Boolean(cli?.cep || cli?.cpf || sug.cep);
  document.getElementById('modal-cliente').style.display = 'flex';
  document.getElementById('mc-nome').focus();
}

export function fecharModalCliente() {
  document.getElementById('modal-cliente').style.display = 'none';
}

export async function salvarClienteModal() {
  const id = document.getElementById('mc-id').value;
  const body = {
    nome: document.getElementById('mc-nome').value.trim(),
    apelido_myp: document.getElementById('mc-apelido').value.trim(),
    whatsapp: document.getElementById('mc-whats').value.trim(),
    cidade: document.getElementById('mc-cidade').value.trim(),
    observacao: document.getElementById('mc-obs').value.trim(),
    cpf: document.getElementById('mc-cpf')?.value.trim() || '',
    email: document.getElementById('mc-email')?.value.trim() || '',
    cep: document.getElementById('mc-cep')?.value.trim() || '',
    logradouro: document.getElementById('mc-logradouro')?.value.trim() || '',
    numero: document.getElementById('mc-numero')?.value.trim() || '',
    complemento: document.getElementById('mc-complemento')?.value.trim() || '',
    bairro: document.getElementById('mc-bairro')?.value.trim() || '',
    uf: document.getElementById('mc-uf')?.value.trim().toUpperCase() || '',
  };
  if (!body.nome) return toast('Informe o nome do cliente.', true);

  let salvo;
  if (id) {
    salvo = await api(`/api/clientes/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    toast('Cliente atualizado.');
  } else {
    salvo = await api('/api/clientes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    toast('Cliente cadastrado.');
  }
  fecharModalCliente();
  await carregarClientes();
  if (state.selecionarClienteAposSalvar && salvo?.id) {
    document.getElementById('v-cliente-id').value = String(salvo.id);
    document.getElementById('v-comprador').value = '';
    if (window.aoTrocarClienteVenda) window.aoTrocarClienteVenda();
  }
}

export async function excluirCliente(id) {
  if (!confirm('Excluir este cliente? (As vendas registradas serão mantidas no histórico.)')) return;
  await api(`/api/clientes/${id}`, { method: 'DELETE' });
  toast('Cliente excluído.');
  await carregarClientes();
}
