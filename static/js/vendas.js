import { api, atualizarBadgesGlobais, codigoCurto, comBotaoCarregando, esc, fmtBRL, fmtNumInput, parseBRL, toast } from './api.js';
import { carregarClientes } from './clientes.js';
import { carregarReservas, criarReservaRapida } from './reservas.js';
import { FORMA_PGTO_LABEL, state } from './state.js';

let buscaTimer;
let vendasTimer;

export function abrirSubTabVenda(nome, btn) {
  document.querySelectorAll('#tab-vendas .subtab').forEach(el => el.classList.remove('active'));
  document.getElementById('vsub-' + nome).classList.add('active');
  document.querySelectorAll('#tab-vendas .subnav button').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (nome === 'historico') carregarVendas();
  if (nome === 'clientes') carregarClientes();
  if (nome === 'reservas') carregarReservas();
}

export function aoTrocarClienteVenda() {
  const cliId = document.getElementById('v-cliente-id').value;
  const inpAvulso = document.getElementById('v-comprador');
  const chkWrap = document.getElementById('v-salvar-cli-wrap');
  const info = document.getElementById('v-cliente-info');
  if (cliId) {
    const cli = state.clientesCache.find(c => String(c.id) === cliId);
    inpAvulso.style.display = 'none';
    chkWrap.style.display = 'none';
    info.textContent = cli ? [cli.whatsapp, cli.cidade, cli.observacao].filter(Boolean).join(' • ') : '';
  } else {
    inpAvulso.style.display = 'inline-block';
    chkWrap.style.display = 'inline-block';
    info.textContent = '';
  }
}

export function alternarCanalVenda() {
  const isMyp = document.getElementById('v-canal').value === 'MYP';
  document.getElementById('v-campos-myp').style.display = isMyp ? 'block' : 'none';
  document.getElementById('v-pendente-myp').checked = !isMyp;
  if (isMyp) {
    document.getElementById('v-forma-pgto').value = 'SALDO_MYP';
  } else {
    if (document.getElementById('v-forma-pgto').value === 'SALDO_MYP') {
      document.getElementById('v-forma-pgto').value = 'PIX';
    }
    document.getElementById('v-taxa-rs').value = '0,00';
    document.getElementById('v-frete-rec').value = '0,00';
    document.getElementById('v-frete-pago').value = '0,00';
    document.getElementById('v-emb').value = '0,00';
  }
  atualizarResumoVenda();
}

export function buscarCartasVenda() {
  clearTimeout(buscaTimer);
  const q = document.getElementById('v-busca').value.trim();
  const box = document.getElementById('v-resultados');
  if (q.length < 2) {
    box.style.display = 'none';
    return;
  }
  buscaTimer = setTimeout(async () => {
    state.resultadosBuscaVenda = await api('/api/estoque/busca?q=' + encodeURIComponent(q));
    box.style.display = 'block';
    box.innerHTML = state.resultadosBuscaVenda.map((i, idx) => `
      <div style="padding:7px 10px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;cursor:pointer;"
           onclick="addCarrinhoIdx(${idx})">
        <div>
          <code>${esc(codigoCurto(i.codigo))}</code> <strong>${esc(i.nome)}</strong>
          <span class="muted">(${esc([i.idioma, i.qualidade, i.raridade].filter(Boolean).join(' / '))}) — ${esc(i.colecao)}</span>
          ${i.observacao ? `<br/><span class="text-amber" style="font-size:11px;">Obs/Pasta: ${esc(i.observacao)}</span>` : ''}
        </div>
        <div class="num"><strong class="text-green">${i.quantidade}x</strong>${(i.qtd_reservada || 0) > 0 ? ` <span class="badge ${(i.qtd_disponivel_visual ?? 0) === 0 ? 'b-red' : 'b-amber'}">Res: ${i.qtd_reservada}</span>` : ''} | ${fmtBRL(i.preco_venda_centavos)}</div>
      </div>
    `).join('') || '<div style="padding:10px;" class="muted">Nada encontrado em estoque.</div>';
  }, 200);
}

export function addCarrinhoIdx(idx) {
  const item = state.resultadosBuscaVenda[idx];
  if (!item) return;
  const ex = state.carrinhoVenda.find(x => x.estoque_item_id === item.id);
  if (ex) {
    if (ex.quantidade < item.quantidade) ex.quantidade++;
    else toast('Quantidade máxima disponível atingida.', true);
  } else {
    state.carrinhoVenda.push({
      estoque_item_id: item.id,
      codigo: item.codigo,
      nome: item.nome,
      variante: [item.idioma, item.qualidade, item.raridade].filter(Boolean).join(' / '),
      observacao: item.observacao || '',
      max: item.quantidade,
      quantidade: 1,
      preco_unitario_centavos: item.preco_venda_centavos || 0,
    });
  }
  document.getElementById('v-busca').value = '';
  document.getElementById('v-resultados').style.display = 'none';
  renderCarrinho();
}

export function adicionarItensAoCarrinhoExterno(itens) {
  let adicionados = 0;
  for (const item of itens || []) {
    if (!item || !item.estoque_item_id || (item.quantidade || 0) <= 0) continue;
    const ex = state.carrinhoVenda.find(x => x.estoque_item_id === item.estoque_item_id);
    if (ex) {
      const limite = item.max ?? ex.max;
      const novaQtd = Math.min(limite, ex.quantidade + item.quantidade);
      if (novaQtd > ex.quantidade) adicionados += (novaQtd - ex.quantidade);
      ex.quantidade = novaQtd;
    } else {
      const limite = item.max ?? item.quantidade;
      const qtd = Math.max(1, Math.min(limite, item.quantidade));
      state.carrinhoVenda.push({
        estoque_item_id: item.estoque_item_id,
        codigo: item.codigo,
        nome: item.nome,
        variante: item.variante || '',
        observacao: item.observacao || '',
        max: limite,
        quantidade: qtd,
        preco_unitario_centavos: item.preco_unitario_centavos || 0,
      });
      adicionados += qtd;
    }
  }
  renderCarrinho();
  abrirSubTabVenda('nova', document.getElementById('subbtn-nova'));
  return adicionados;
}

export function renderCarrinho() {
  document.getElementById('v-carrinho').innerHTML = state.carrinhoVenda.map((it, idx) => `
    <tr>
      <td class="nowrap"><code>${esc(codigoCurto(it.codigo))}</code></td>
      <td>
        <strong>${esc(it.nome)}</strong>
        <div class="muted" style="font-size:11px;">${esc(it.variante)}${it.observacao ? ` • <span class="text-amber">${esc(it.observacao)}</span>` : ''}</div>
      </td>
      <td style="text-align:center;" class="nowrap">
        <div class="qty-box">
          <button type="button" class="qty-btn" onclick="ajustarQtdCarrinho(${idx}, -1)">−</button>
          <input type="number" min="1" max="${it.max}" value="${it.quantidade}" class="qty-input qty-pos"
            onchange="atualizarQtdCarrinho(${idx}, this.value)" />
          <button type="button" class="qty-btn" onclick="ajustarQtdCarrinho(${idx}, 1)">+</button>
        </div>
      </td>
      <td class="num"><input type="text" value="${fmtNumInput(it.preco_unitario_centavos)}" style="width:82px;text-align:right;"
        onchange="atualizarPrecoCarrinho(${idx}, this.value)" /></td>
      <td class="num"><strong>${fmtBRL(it.quantidade * it.preco_unitario_centavos)}</strong></td>
      <td><button class="btn btn-red btn-sm" onclick="removerItemCarrinho(${idx})">X</button></td>
    </tr>
  `).join('') || '<tr><td colspan="6" class="muted">Nenhuma carta adicionada. Use a barra de busca acima.</td></tr>';
  recalcularTaxaPct();
}

export function atualizarQtdCarrinho(idx, valStr) {
  const it = state.carrinhoVenda[idx];
  if (!it) return;
  it.quantidade = Math.max(1, Math.min(it.max, parseInt(valStr || '1', 10)));
  recalcularTaxaPct();
  renderCarrinho();
}

export function atualizarPrecoCarrinho(idx, valStr) {
  const it = state.carrinhoVenda[idx];
  if (!it) return;
  it.preco_unitario_centavos = parseBRL(valStr);
  recalcularTaxaPct();
  renderCarrinho();
}

export function removerItemCarrinho(idx) {
  state.carrinhoVenda.splice(idx, 1);
  recalcularTaxaPct();
  renderCarrinho();
}

export function ajustarQtdCarrinho(idx, delta) {
  const it = state.carrinhoVenda[idx];
  if (!it) return;
  it.quantidade = Math.max(1, Math.min(it.max, it.quantidade + delta));
  recalcularTaxaPct();
  renderCarrinho();
}

export function recalcularTaxaPct() {
  const subtotal = state.carrinhoVenda.reduce((s, i) => s + i.quantidade * i.preco_unitario_centavos, 0);
  const desc = parseBRL(document.getElementById('v-desconto').value);
  const base = Math.max(0, subtotal - desc);
  if (document.getElementById('v-canal').value === 'MYP') {
    const pct = parseFloat(document.getElementById('v-taxa-pct').value || '0');
    document.getElementById('v-taxa-rs').value = fmtNumInput(Math.round(base * (pct / 100)));
  }
  atualizarResumoVenda();
}

export function atualizarResumoVenda() {
  const subtotal = state.carrinhoVenda.reduce((s, i) => s + i.quantidade * i.preco_unitario_centavos, 0);
  const desc = parseBRL(document.getElementById('v-desconto').value);
  const taxa = parseBRL(document.getElementById('v-taxa-rs').value);
  const fRec = parseBRL(document.getElementById('v-frete-rec').value);
  const fPag = parseBRL(document.getElementById('v-frete-pago').value);
  const emb = parseBRL(document.getElementById('v-emb').value);
  const saldoFrete = fRec - fPag - emb;
  const liq = subtotal - desc - taxa + saldoFrete;
  const totalItens = state.carrinhoVenda.reduce((s, i) => s + i.quantidade, 0);
  document.getElementById('v-resumo-valores').innerHTML =
    `${totalItens} carta(s) | Subtotal: ${fmtBRL(subtotal)}` +
    (desc > 0 ? ` | Desc: -${fmtBRL(desc)}` : '') +
    ` | Saldo Frete: <span class="${saldoFrete >= 0 ? 'text-green' : 'text-red'}">${fmtBRL(saldoFrete)}</span>` +
    ` | Líquido: <span class="text-green">${fmtBRL(liq)}</span>`;
}

export async function salvarVenda(btn) {
  if (!state.carrinhoVenda.length) return toast('Adicione ao menos uma carta.', true);
  await comBotaoCarregando(btn, async () => {
    const cliVal = document.getElementById('v-cliente-id').value;
    await api('/api/vendas', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        data: document.getElementById('v-data').value,
        canal: document.getElementById('v-canal').value,
        cliente_id: cliVal ? parseInt(cliVal, 10) : null,
        comprador: document.getElementById('v-comprador').value.trim(),
        salvar_cliente_novo: document.getElementById('v-salvar-cli').checked,
        desconto_centavos: parseBRL(document.getElementById('v-desconto').value),
        forma_pagamento: document.getElementById('v-forma-pgto').value,
        status_pagamento: document.getElementById('v-status-pgto').value,
        taxa_myp_centavos: parseBRL(document.getElementById('v-taxa-rs').value),
        frete_recebido_centavos: parseBRL(document.getElementById('v-frete-rec').value),
        frete_custo_real_centavos: parseBRL(document.getElementById('v-frete-pago').value),
        custo_embalagem_centavos: parseBRL(document.getElementById('v-emb').value),
        observacao: document.getElementById('v-obs').value.trim(),
        marcar_pendente_myp: document.getElementById('v-pendente-myp').checked,
        reserva_id: state.reservaEmConversaoId || null,
        itens: state.carrinhoVenda.map(i => ({
          estoque_item_id: i.estoque_item_id,
          quantidade: i.quantidade,
          preco_unitario_centavos: i.preco_unitario_centavos,
        })),
      }),
    });
    state.carrinhoVenda = [];
    state.compradorSugeridoMyp = null;
    state.reservaEmConversaoId = null;
    const resBanner = document.getElementById('v-reserva-banner');
    if (resBanner) resBanner.style.display = 'none';
    const bannerMyp = document.getElementById('v-myp-import-banner');
    if (bannerMyp) {
      bannerMyp.style.display = 'none';
      bannerMyp.innerHTML = '';
    }
    document.getElementById('v-cliente-id').value = '';
    document.getElementById('v-comprador').value = '';
    document.getElementById('v-obs').value = '';
    document.getElementById('v-desconto').value = '0,00';
    document.getElementById('v-taxa-rs').value = '0,00';
    document.getElementById('v-frete-rec').value = '0,00';
    document.getElementById('v-frete-pago').value = '0,00';
    document.getElementById('v-emb').value = '0,00';
    document.getElementById('v-status-pgto').value = 'PAGO';
    aoTrocarClienteVenda();
    renderCarrinho();
    toast('Venda registrada e estoque abatido.');
    await carregarClientes();
    await carregarVendas();
    atualizarBadgesGlobais();
  });
}

export function cancelarVinculoReserva() {
  state.reservaEmConversaoId = null;
  const banner = document.getElementById('v-reserva-banner');
  if (banner) banner.style.display = 'none';
}

export async function salvarComoReserva(btn) {
  if (!state.carrinhoVenda.length) return toast('Adicione ao menos uma carta.', true);
  await comBotaoCarregando(btn, async () => {
    const cliVal = document.getElementById('v-cliente-id').value;
    const res = await criarReservaRapida({
      cliente_id: cliVal || null,
      comprador: document.getElementById('v-comprador').value.trim(),
      observacao: document.getElementById('v-obs').value.trim(),
      itens: state.carrinhoVenda,
    });
    if (res) {
      state.carrinhoVenda = [];
      cancelarVinculoReserva();
      renderCarrinho();
    }
  });
}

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

export async function abrirModalImportarPedidoMyp() {
  const modal = document.getElementById('modal-importar-pedido-myp');
  const ta = document.getElementById('imp-pedido-json');
  const dupBox = document.getElementById('imp-pedido-duplicado');
  dupBox.style.display = 'none';
  dupBox.innerHTML = '';
  ta.value = '';
  modal.style.display = 'flex';
  if (navigator.clipboard?.readText) {
    try {
      const txt = (await navigator.clipboard.readText()).trim();
      if (txt.startsWith('{') && txt.includes('controle_ygo_pedido_myp_v1')) {
        ta.value = txt;
      }
    } catch (_) {
      // Sem permissão automática de clipboard; usuário cola manualmente
    }
  }
  ta.focus();
}

export function fecharModalImportarPedidoMyp() {
  document.getElementById('modal-importar-pedido-myp').style.display = 'none';
}

export async function lerClipboardPedidoMyp() {
  if (!navigator.clipboard?.readText) return toast('Clipboard indisponível; cole manualmente com Ctrl+V.', true);
  try {
    const txt = await navigator.clipboard.readText();
    document.getElementById('imp-pedido-json').value = txt;
    toast('Texto lido da área de transferência.');
  } catch (_) {
    toast('Permissão de leitura do clipboard negada; cole com Ctrl+V.', true);
  }
}

export async function carregarPedidoMypNaVenda(btn, forcarDuplicado = false) {
  const bruto = document.getElementById('imp-pedido-json').value.trim();
  if (!bruto) return toast('Cole o JSON do pedido MYP.', true);

  let payload;
  try {
    payload = JSON.parse(bruto);
  } catch (_) {
    return toast('JSON inválido. Copie novamente no MYP.', true);
  }

  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/vendas/importar-pedido-myp', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    const dupBox = document.getElementById('imp-pedido-duplicado');
    if (res.duplicado && !forcarDuplicado) {
      dupBox.style.display = 'block';
      dupBox.innerHTML = `
        <div class="row-between">
          <span><strong>Atenção:</strong> O Pedido MYP #${esc(res.pedido_id)} já foi lançado na <strong>Venda #${res.venda_existente_id}</strong>.</span>
          <button type="button" class="btn btn-amber btn-sm" onclick="carregarPedidoMypNaVenda(this, true)">Carregar mesmo assim</button>
        </div>
      `;
      return;
    }

    fecharModalImportarPedidoMyp();

    document.getElementById('v-canal').value = 'MYP';
    alternarCanalVenda();

    if (res.data) document.getElementById('v-data').value = res.data;
    document.getElementById('v-status-pgto').value = res.status_pagamento === 'PENDENTE' ? 'PENDENTE' : 'PAGO';
    document.getElementById('v-forma-pgto').value = 'SALDO_MYP';
    document.getElementById('v-pendente-myp').checked = false;
    document.getElementById('v-desconto').value = '0,00';
    document.getElementById('v-taxa-pct').value = String(res.valores?.taxa_pct ?? 0);
    document.getElementById('v-frete-rec').value = fmtNumInput(res.valores?.frete_recebido_centavos ?? 0);
    document.getElementById('v-obs').value = res.observacao_sugerida || '';

    if (res.cliente_match?.id) {
      state.compradorSugeridoMyp = null;
      document.getElementById('v-cliente-id').value = String(res.cliente_match.id);
      aoTrocarClienteVenda();
    } else {
      state.compradorSugeridoMyp = res.comprador_sugerido || null;
      document.getElementById('v-cliente-id').value = '';
      aoTrocarClienteVenda();
      document.getElementById('v-comprador').value = res.comprador_sugerido?.nome || res.comprador_sugerido?.apelido_myp || '';
      document.getElementById('v-salvar-cli').checked = true;
    }

    const novoCarrinho = [];
    const alertas = [];
    for (const it of (res.itens || [])) {
      if (it.estoque_item) {
        const est = it.estoque_item;
        const qtd = Math.max(1, Math.min(est.quantidade, it.quantidade_pedida || 1));
        novoCarrinho.push({
          estoque_item_id: est.id,
          codigo: est.codigo,
          nome: est.nome,
          variante: [est.idioma, est.qualidade, est.raridade].filter(Boolean).join(' / '),
          observacao: est.observacao || '',
          max: est.quantidade,
          quantidade: qtd,
          preco_unitario_centavos: it.preco_unitario_centavos || est.preco_venda_centavos || 0,
        });
      }
      if (it.status_match !== 'EXATO') {
        const desc = `${it.item_myp?.codigo || ''} ${it.item_myp?.nome || ''}`.trim();
        alertas.push(`<li><strong>${esc(it.status_match)}</strong> — ${esc(desc)}: ${esc(it.aviso)}</li>`);
      }
    }

    state.carrinhoVenda = novoCarrinho;
    renderCarrinho();
    // Preservar taxa exata vinda do MYP após renderCarrinho()
    document.getElementById('v-taxa-rs').value = fmtNumInput(res.valores?.taxa_myp_centavos ?? 0);
    atualizarResumoVenda();

    const banner = document.getElementById('v-myp-import-banner');
    const partesBanner = [];
    if (!res.cliente_match && res.comprador_sugerido?.nome) {
      const nick = res.comprador_sugerido.apelido_myp ? ` (${esc(res.comprador_sugerido.apelido_myp)})` : '';
      partesBanner.push(
        `<div class="row-between" style="margin-bottom:${alertas.length ? '6px' : '0'};">
          <span>Cliente novo: <strong>${esc(res.comprador_sugerido.nome)}</strong>${nick}${res.comprador_sugerido.cidade ? ` — ${esc(res.comprador_sugerido.cidade)}` : ''}</span>
          <button type="button" class="btn btn-purple btn-sm" onclick="abrirModalCliente(null, true)">Cadastrar Cliente Completo</button>
        </div>`
      );
    }
    if (alertas.length) {
      partesBanner.push(`<strong>Itens para revisar antes de finalizar:</strong><ul style="margin:4px 0 0 18px;padding:0;">${alertas.join('')}</ul>`);
    }
    if (partesBanner.length) {
      banner.innerHTML = partesBanner.join('');
      banner.style.display = 'block';
    } else {
      banner.innerHTML = '';
      banner.style.display = 'none';
    }

    toast(`Pedido MYP #${res.pedido_id} carregado (${novoCarrinho.length} item(ns) no carrinho).`);
  });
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
