import { api, atualizarBadgesGlobais, codigoCurto, esc, fmtBRL, toast } from './api.js';
import { carregarClientes } from './clientes.js';
import { FORMA_PGTO_LABEL, state } from './state.js';

let vendasTimer;

function obterParamsFiltroVendas() {
  const params = new URLSearchParams();
  const q = document.getElementById('vf-q')?.value.trim();
  const cli = document.getElementById('vf-cliente')?.value;
  const canal = document.getElementById('vf-canal')?.value;
  const st = document.getElementById('vf-status')?.value;
  const ini = document.getElementById('vf-ini')?.value;
  const fim = document.getElementById('vf-fim')?.value;
  if (q) params.set('q', q);
  if (cli) params.set('cliente_id', cli);
  if (canal) params.set('canal', canal);
  if (st) params.set('status_pagamento', st);
  if (ini) params.set('data_ini', ini);
  if (fim) params.set('data_fim', fim);
  return params.toString();
}

export function carregarVendasDebounced() {
  clearTimeout(vendasTimer);
  vendasTimer = setTimeout(carregarVendas, 220);
}

export function limparFiltrosVendas() {
  ['vf-q', 'vf-cliente', 'vf-canal', 'vf-status', 'vf-ini', 'vf-fim'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  carregarVendas();
}

export function exportarVendasCSV() {
  const qs = obterParamsFiltroVendas();
  window.location.href = '/api/vendas/exportar-csv' + (qs ? '?' + qs : '');
}

export async function carregarVendas() {
  const qs = obterParamsFiltroVendas();
  const data = await api('/api/vendas' + (qs ? '?' + qs : ''));
  state.vendasCache = data.vendas || [];
  const r = data.resumo || {};

  const strip = document.getElementById('vf-resumo');
  if (strip) {
    strip.innerHTML = `
      <span><strong>${r.qtd_vendas || 0}</strong> venda(s)</span>
      <span><strong>${r.qtd_cartas || 0}</strong> carta(s)</span>
      <span>Bruto: <strong>${fmtBRL(r.bruto_total || 0)}</strong></span>
      <span>Líquido: <strong class="text-green">${fmtBRL(r.liquido_total || 0)}</strong></span>
      ${r.pendente_total > 0 ? `<span>A receber: <strong class="text-amber">${fmtBRL(r.pendente_total)}</strong></span>` : ''}
    `;
  }

  document.getElementById('v-historico').innerHTML = state.vendasCache.map(v => {
    const primeiro = v.itens[0];
    const resumoItens = primeiro
      ? `<strong>${v.qtd_cartas} carta(s)</strong> — ${primeiro.quantidade}x ${esc(codigoCurto(primeiro.codigo_snapshot))} ${esc(primeiro.nome_snapshot)}${v.itens.length > 1 ? ` <span class="muted">(+${v.itens.length - 1})</span>` : ''}`
      : '—';
    const pgtoBadge = v.status_pagamento === 'PENDENTE'
      ? `<span class="badge b-amber">Pendente</span>`
      : `<span class="badge b-green">Pago</span>`;

    return `<tr class="sale-row">
      <td class="muted">#${v.id}</td>
      <td class="nowrap">${v.data}</td>
      <td>
        <strong>${esc(v.cliente_nome || 'Não informado')}</strong>
        ${v.cliente_apelido ? `<div class="muted" style="font-size:11px;">${esc(v.cliente_apelido)}</div>` : ''}
      </td>
      <td><span class="badge ${v.canal === 'MYP' ? 'b-blue' : 'b-green'}">${v.canal}</span></td>
      <td class="nowrap">${pgtoBadge} <span class="muted" style="font-size:11px;">${esc(FORMA_PGTO_LABEL[v.forma_pagamento] || v.forma_pagamento)}</span></td>
      <td style="cursor:pointer;" onclick="abrirDetalheVenda(${v.id})">
        <div>${resumoItens}</div>
        ${v.observacao ? `<div class="text-amber" style="font-size:11px;">Obs: ${esc(v.observacao)}</div>` : ''}
      </td>
      <td class="num">${fmtBRL(v.bruto_final_centavos)}</td>
      <td class="num text-green"><strong>${fmtBRL(v.liquido_centavos)}</strong></td>
      <td class="nowrap">
        <button class="btn btn-ghost btn-sm" onclick="abrirDetalheVenda(${v.id})">Detalhes</button>
        ${v.status_pagamento === 'PENDENTE' ? `<button class="btn btn-green btn-sm" onclick="alternarStatusVenda(${v.id}, 'PAGO')">Pagar</button>` : ''}
        <button class="btn btn-red btn-sm" onclick="excluirVenda(${v.id})">Estornar</button>
      </td>
    </tr>`;
  }).join('') || '<tr><td colspan="9" class="muted">Nenhuma venda encontrada com os filtros atuais.</td></tr>';
}

export function abrirDetalheVenda(vendaId) {
  const v = state.vendasCache.find(x => x.id === vendaId);
  if (!v) return;
  document.getElementById('vd-titulo').textContent = `Venda #${v.id} — ${v.data} (${v.canal})`;

  const saldoFrete = (v.frete_recebido_centavos || 0) - (v.frete_custo_real_centavos || 0) - (v.custo_embalagem_centavos || 0);
  const proxStatus = v.status_pagamento === 'PENDENTE' ? 'PAGO' : 'PENDENTE';

  document.getElementById('vd-conteudo').innerHTML = `
    <div class="summary-strip" style="justify-content:space-between;">
      <div>
        <div><strong>Cliente:</strong> ${esc(v.cliente_nome || 'Não informado')} ${v.cliente_apelido ? `(${esc(v.cliente_apelido)})` : ''}</div>
        ${v.cliente_whatsapp || v.cliente_cidade ? `<div class="muted" style="font-size:11px;">${esc([v.cliente_whatsapp, v.cliente_cidade].filter(Boolean).join(' • '))}</div>` : ''}
      </div>
      <div>
        <span class="badge ${v.status_pagamento === 'PENDENTE' ? 'b-amber' : 'b-green'}">${v.status_pagamento}</span>
        <span class="badge b-blue">${esc(FORMA_PGTO_LABEL[v.forma_pagamento] || v.forma_pagamento)}</span>
      </div>
    </div>

    <div class="table-wrap" style="max-height:38vh;margin-bottom:10px;">
      <table>
        <thead><tr><th>Código</th><th>Carta / Variante</th><th class="num">Qtd</th><th class="num">Unit.</th><th class="num">Total</th></tr></thead>
        <tbody>
          ${v.itens.map(i => `
            <tr>
              <td class="nowrap"><code>${esc(codigoCurto(i.codigo_snapshot))}</code></td>
              <td>${esc(i.nome_snapshot)} <div class="muted" style="font-size:11px;">${esc(i.variante_snapshot)}</div></td>
              <td class="num">${i.quantidade}x</td>
              <td class="num">${fmtBRL(i.preco_unitario_centavos)}</td>
              <td class="num"><strong>${fmtBRL(i.quantidade * i.preco_unitario_centavos)}</strong></td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    </div>

    <div class="summary-strip">
      <span>Subtotal: <strong>${fmtBRL(v.subtotal_cartas_centavos)}</strong></span>
      ${v.desconto_centavos > 0 ? `<span>Desconto: <strong class="text-amber">-${fmtBRL(v.desconto_centavos)}</strong></span>` : ''}
      ${v.taxa_myp_centavos > 0 ? `<span>Taxa MYP: <strong class="text-red">-${fmtBRL(v.taxa_myp_centavos)}</strong></span>` : ''}
      ${saldoFrete !== 0 ? `<span>Saldo Frete: <strong class="${saldoFrete >= 0 ? 'text-green' : 'text-red'}">${fmtBRL(saldoFrete)}</strong></span>` : ''}
      <span>Líquido: <strong class="text-green">${fmtBRL(v.liquido_centavos)}</strong></span>
    </div>

    <div class="row" style="margin-bottom:12px;">
      <input type="text" id="vd-obs-edit" value="${esc(v.observacao || '')}" placeholder="Observação da venda..." style="flex:1;" />
      <button class="btn btn-ghost btn-sm" onclick="salvarObsVenda(${v.id})">Salvar Obs</button>
    </div>

    <div id="vd-envio-box"></div>

    <div class="row-between">
      <div class="row">
        <button class="btn btn-purple" onclick="copiarResumoWhatsApp(${v.id})">Copiar Resumo (WhatsApp)</button>
        <button class="btn btn-blue" onclick="abrirModalPicking('venda', ${v.id})">Imprimir Separação / Comprovante</button>
        <button class="btn ${proxStatus === 'PAGO' ? 'btn-green' : 'btn-amber'}" onclick="alternarStatusVenda(${v.id}, '${proxStatus}', true)">
          ${proxStatus === 'PAGO' ? 'Marcar como PAGO' : 'Marcar como PENDENTE'}
        </button>
      </div>
      <button class="btn btn-red" onclick="excluirVenda(${v.id}, true)">Estornar Venda</button>
    </div>
  `;
  window.renderizarBoxEnvioVenda?.(v);
  document.getElementById('modal-venda-detalhe').style.display = 'flex';
}

export function fecharModalVendaDetalhe() {
  document.getElementById('modal-venda-detalhe').style.display = 'none';
}

export async function alternarStatusVenda(vendaId, novoStatus, reabrir = false) {
  await api(`/api/vendas/${vendaId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status_pagamento: novoStatus }),
  });
  toast(`Venda #${vendaId} marcada como ${novoStatus}.`);
  await carregarClientes();
  await carregarVendas();
  atualizarBadgesGlobais();
  if (reabrir) abrirDetalheVenda(vendaId);
}

export async function salvarObsVenda(vendaId) {
  const obs = document.getElementById('vd-obs-edit').value.trim();
  await api(`/api/vendas/${vendaId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ observacao: obs }),
  });
  toast('Observação atualizada.');
  await carregarVendas();
  abrirDetalheVenda(vendaId);
}

export async function copiarResumoWhatsApp(vendaId) {
  const v = state.vendasCache.find(x => x.id === vendaId);
  if (!v) return;
  const linhas = [
    `*Pedido #${v.id}* (${v.data})`,
    v.cliente_nome ? `Cliente: ${v.cliente_nome}` : '',
    '',
    ...v.itens.map(i => `• ${i.quantidade}x ${codigoCurto(i.codigo_snapshot)} ${i.nome_snapshot} — ${fmtBRL(i.quantidade * i.preco_unitario_centavos)}`),
    '',
    v.desconto_centavos > 0 ? `Desconto: -${fmtBRL(v.desconto_centavos)}` : '',
    v.frete_recebido_centavos > 0 ? `Frete: ${fmtBRL(v.frete_recebido_centavos)}` : '',
    `*Total: ${fmtBRL(v.bruto_final_centavos + (v.frete_recebido_centavos || 0))}*`,
    `Status: ${v.status_pagamento === 'PENDENTE' ? 'Em aberto' : 'Pago'} (${FORMA_PGTO_LABEL[v.forma_pagamento] || v.forma_pagamento})`,
    v.observacao ? `Obs: ${v.observacao}` : '',
  ].filter(Boolean);
  await navigator.clipboard.writeText(linhas.join('\n'));
  toast('Resumo copiado para colar no WhatsApp.');
}

export async function excluirVenda(id, fecharModal = false) {
  if (!confirm('Estornar esta venda e devolver as cartas ao estoque?')) return;
  await api(`/api/vendas/${id}`, { method: 'DELETE' });
  if (fecharModal) fecharModalVendaDetalhe();
  toast('Venda estornada.');
  await carregarClientes();
  await carregarVendas();
  atualizarBadgesGlobais();
}
