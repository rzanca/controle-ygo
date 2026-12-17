import { api, atualizarBadgesGlobais, codigoCurto, esc, fmtBRL, toast } from './api.js';
import { state } from './state.js';

let reservasCache = [];
let reservaEditando = null;

const STATUS_BADGE = {
  ATIVA: { cls: 'b-amber', label: 'Ativa' },
  CONVERTIDA: { cls: 'b-green', label: 'Convertida' },
  CANCELADA: { cls: 'b-red', label: 'Cancelada' },
};

export function dataValidadePadrao(dias = 3) {
  const dt = new Date();
  dt.setDate(dt.getDate() + dias);
  return dt.toISOString().slice(0, 10);
}

export async function criarReservaRapida({ cliente_id = null, comprador = '', observacao = '', itens = [] }) {
  if (!itens.length) {
    toast('Nenhum item selecionado para reservar.', true);
    return null;
  }
  const sugestao = dataValidadePadrao(3);
  const validoAte = window.prompt('Reserva válida até (AAAA-MM-DD):', sugestao);
  if (!validoAte) return null;

  const res = await api('/api/reservas', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      valido_ate: validoAte.trim(),
      cliente_id: cliente_id ? parseInt(cliente_id, 10) : null,
      comprador: (comprador || '').trim(),
      observacao: (observacao || '').trim(),
      itens: itens.map(i => ({
        estoque_item_id: i.estoque_item_id,
        quantidade: i.quantidade,
        preco_unitario_centavos: i.preco_unitario_centavos || 0,
      })),
    }),
  });
  await atualizarBadgesGlobais();
  toast(`Reserva #${res.id} criada até ${res.valido_ate} (sem abater estoque).`);
  return res;
}

export async function carregarReservas() {
  const statusEl = document.getElementById('res-filtro-status');
  const status = statusEl ? statusEl.value : 'ATIVA';
  reservasCache = await api('/api/reservas?status=' + encodeURIComponent(status));

  const resumoEl = document.getElementById('res-resumo');
  if (resumoEl) {
    const totalVal = reservasCache.reduce((s, r) => s + (r.total_centavos || 0), 0);
    const vencidas = reservasCache.filter(r => r.vencida).length;
    resumoEl.innerHTML = `${reservasCache.length} reserva(s) • Total est.: <strong>${fmtBRL(totalVal)}</strong>` +
      (vencidas > 0 ? ` • <span class="text-red"><strong>${vencidas} vencida(s)</strong></span>` : '');
  }

  const tbody = document.getElementById('res-tbody');
  if (!tbody) return;

  tbody.innerHTML = reservasCache.map(r => {
    const st = STATUS_BADGE[r.status] || { cls: 'b-amber', label: r.status };
    const vencBadge = r.vencida ? ' <span class="badge b-red">Vencida</span>' : '';
    const itensResumo = (r.itens || [])
      .map(it => `${it.quantidade}x ${esc(codigoCurto(it.codigo_snapshot))} ${esc(it.nome_snapshot)}`)
      .join(' • ');
    const obsHtml = r.observacao ? `<div class="text-amber" style="font-size:11px;">Obs: ${esc(r.observacao)}</div>` : '';
    const vendaRef = r.venda_id ? ` <span class="muted">(Venda #${r.venda_id})</span>` : '';

    const acoes = r.status === 'ATIVA'
      ? `
        <button type="button" class="btn btn-amber btn-sm" onclick="prorrogarReserva(${r.id}, 3)" title="Prorrogar validade em +3 dias">+3d</button>
        <button type="button" class="btn btn-ghost btn-sm" onclick="abrirModalEditarReserva(${r.id})">Editar</button>
        <button type="button" class="btn btn-green btn-sm" onclick="converterReservaEmVenda(${r.id})">Virar Venda</button>
        <button type="button" class="btn btn-ghost btn-sm" onclick="abrirModalPicking('reserva', ${r.id})">Picking</button>
        <button type="button" class="btn btn-blue btn-sm" onclick="copiarWhatsAppReserva(${r.id})">WhatsApp</button>
        <button type="button" class="btn btn-red btn-sm" onclick="cancelarReserva(${r.id})">Cancelar</button>
      `
      : `
        <button type="button" class="btn btn-ghost btn-sm" onclick="abrirModalPicking('reserva', ${r.id})">Picking</button>
        <button type="button" class="btn btn-blue btn-sm" onclick="copiarWhatsAppReserva(${r.id})">WhatsApp</button>
        <button type="button" class="btn btn-ghost btn-sm" onclick="excluirReserva(${r.id})">Excluir</button>
      `;

    return `
      <tr class="${r.vencida && r.status === 'ATIVA' ? 'res-vencida-row' : ''}">
        <td class="nowrap"><strong>#${r.id}</strong></td>
        <td class="nowrap">${esc(r.valido_ate)}${vencBadge}</td>
        <td><strong>${esc(r.cliente_nome)}</strong></td>
        <td style="text-align:center;"><strong>${r.qtd_cartas}</strong></td>
        <td class="num nowrap"><strong>${fmtBRL(r.total_centavos)}</strong></td>
        <td><div style="font-size:12px;">${itensResumo}</div>${obsHtml}</td>
        <td class="nowrap"><span class="badge ${st.cls}">${esc(st.label)}</span>${vendaRef}</td>
        <td class="nowrap">${acoes}</td>
      </tr>
    `;
  }).join('') || '<tr><td colspan="8" class="muted">Nenhuma reserva encontrada neste filtro.</td></tr>';
}

export function converterReservaEmVenda(id) {
  const r = reservasCache.find(x => x.id === id);
  if (!r) return;

  const itensValidos = [];
  const indisponiveis = [];
  for (const it of (r.itens || [])) {
    if (!it.estoque_item_id || (it.estoque_atual ?? 0) <= 0) {
      indisponiveis.push(`${it.codigo_snapshot} ${it.nome_snapshot}`);
      continue;
    }
    const max = it.estoque_atual;
    itensValidos.push({
      estoque_item_id: it.estoque_item_id,
      codigo: it.codigo_snapshot,
      nome: it.nome_snapshot,
      variante: it.variante_snapshot || '',
      observacao: '',
      max,
      quantidade: Math.max(1, Math.min(max, it.quantidade)),
      preco_unitario_centavos: it.preco_unitario_centavos || 0,
    });
  }

  if (!itensValidos.length) {
    toast('Nenhum item desta reserva possui estoque disponível no momento.', true);
    return;
  }

  state.reservaEmConversaoId = r.id;
  state.carrinhoVenda = itensValidos;

  const cliSel = document.getElementById('v-cliente-id');
  const compInp = document.getElementById('v-comprador');
  const obsInp = document.getElementById('v-obs');

  if (r.cliente_id && cliSel) {
    cliSel.value = String(r.cliente_id);
  } else if (cliSel) {
    cliSel.value = '';
  }
  window.aoTrocarClienteVenda?.();
  if (!r.cliente_id && compInp) {
    compInp.value = r.comprador || '';
  }
  if (obsInp) obsInp.value = r.observacao || '';

  const banner = document.getElementById('v-reserva-banner');
  if (banner) {
    const avisoIndisp = indisponiveis.length
      ? ` <span class="text-red">(Sem estoque: ${esc(indisponiveis.join(', '))})</span>`
      : '';
    banner.style.display = 'block';
    banner.innerHTML = `
      <div class="row-between">
        <span><strong>Convertendo Reserva #${r.id}</strong> (válida até ${esc(r.valido_ate)}): ao finalizar a venda, a reserva será marcada como <strong>CONVERTIDA</strong>.${avisoIndisp}</span>
        <button type="button" class="btn btn-ghost btn-sm" onclick="cancelarVinculoReserva()">Cancelar vínculo</button>
      </div>
    `;
  }

  window.renderCarrinho?.();
  window.abrirSubTabVenda?.('nova', document.getElementById('subbtn-nova'));
  toast(`Reserva #${r.id} carregada em Nova Venda.`);
}

export async function copiarWhatsAppReserva(id) {
  const r = reservasCache.find(x => x.id === id);
  if (!r) return;
  const linhas = [
    `*Reserva #${r.id} — Controle YGO*`,
    `Cliente: ${r.cliente_nome}`,
    `Válida até: *${r.valido_ate}*`,
    '',
  ];
  for (const it of (r.itens || [])) {
    const sub = it.quantidade * it.preco_unitario_centavos;
    const det = [codigoCurto(it.codigo_snapshot), it.variante_snapshot].filter(Boolean).join(' • ');
    linhas.push(`• ${it.quantidade}x ${it.nome_snapshot} (${det}) — ${fmtBRL(sub)}`);
  }
  linhas.push('', `*Total estimado:* ${fmtBRL(r.total_centavos)}`);
  if (r.observacao) linhas.push(`_Obs:_ ${r.observacao}`);

  try {
    await navigator.clipboard.writeText(linhas.join('\n'));
    toast('Resumo da reserva copiado para WhatsApp!');
  } catch {
    toast('Não foi possível copiar automaticamente.', true);
  }
}

export async function cancelarReserva(id) {
  if (!confirm(`Cancelar a Reserva #${id} e liberar a trava visual do estoque?`)) return;
  await api(`/api/reservas/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: 'CANCELADA' }),
  });
  await carregarReservas();
  await atualizarBadgesGlobais();
  toast(`Reserva #${id} cancelada.`);
}

export async function excluirReserva(id) {
  if (!confirm(`Excluir permanentemente o registro da Reserva #${id}?`)) return;
  await api(`/api/reservas/${id}`, { method: 'DELETE' });
  await carregarReservas();
  await atualizarBadgesGlobais();
  toast(`Reserva #${id} excluída.`);
}

export async function prorrogarReserva(id, dias = 3) {
  const res = await api(`/api/reservas/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ estender_dias: dias }),
  });
  await carregarReservas();
  await atualizarBadgesGlobais();
  toast(`Reserva #${id} prorrogada até ${res.valido_ate}.`);
}

function renderizarItensModalEditarReserva() {
  const tbody = document.getElementById('res-edit-itens');
  if (!tbody || !reservaEditando) return;
  tbody.innerHTML = reservaEditando.itens.map((it, idx) => `
    <tr>
      <td><code>${esc(codigoCurto(it.codigo_snapshot))}</code> ${esc(it.nome_snapshot)} <span class="muted">${esc(it.variante_snapshot || '')}</span></td>
      <td style="text-align:center;">
        <input type="number" min="1" value="${it.quantidade}" style="width:62px;text-align:center;"
          onchange="ajustarItemReservaModal(${idx}, this.value)" />
      </td>
      <td class="num">${fmtBRL(it.preco_unitario_centavos)}</td>
      <td><button type="button" class="btn btn-red btn-sm" onclick="removerItemReservaModal(${idx})">X</button></td>
    </tr>
  `).join('') || '<tr><td colspan="4" class="muted">Nenhum item na reserva.</td></tr>';
}

export function abrirModalEditarReserva(id) {
  const r = reservasCache.find(x => x.id === id);
  if (!r) return;
  reservaEditando = {
    id: r.id,
    valido_ate: r.valido_ate || '',
    observacao: r.observacao || '',
    itens: (r.itens || []).map(it => ({ ...it })),
  };
  document.getElementById('res-edit-titulo').textContent = `Editar Reserva #${r.id} — ${r.cliente_nome}`;
  document.getElementById('res-edit-validade').value = reservaEditando.valido_ate;
  document.getElementById('res-edit-obs').value = reservaEditando.observacao;
  renderizarItensModalEditarReserva();
  document.getElementById('modal-editar-reserva').style.display = 'flex';
}

export function fecharModalEditarReserva() {
  document.getElementById('modal-editar-reserva').style.display = 'none';
  reservaEditando = null;
}

export function ajustarItemReservaModal(idx, val) {
  if (!reservaEditando || !reservaEditando.itens[idx]) return;
  reservaEditando.itens[idx].quantidade = Math.max(1, parseInt(val || '1', 10));
}

export function removerItemReservaModal(idx) {
  if (!reservaEditando) return;
  if (reservaEditando.itens.length <= 1) return toast('A reserva precisa ter ao menos 1 item.', true);
  reservaEditando.itens.splice(idx, 1);
  renderizarItensModalEditarReserva();
}

export async function salvarEdicaoReserva() {
  if (!reservaEditando) return;
  const validoAte = document.getElementById('res-edit-validade').value.trim();
  const obs = document.getElementById('res-edit-obs').value.trim();
  await api(`/api/reservas/${reservaEditando.id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      valido_ate: validoAte,
      observacao: obs,
      itens: reservaEditando.itens.map(it => ({
        estoque_item_id: it.estoque_item_id,
        quantidade: it.quantidade,
        preco_unitario_centavos: it.preco_unitario_centavos,
      })),
    }),
  });
  const rid = reservaEditando.id;
  fecharModalEditarReserva();
  await carregarReservas();
  await atualizarBadgesGlobais();
  toast(`Reserva #${rid} atualizada.`);
}
