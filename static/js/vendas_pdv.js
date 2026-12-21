import { api, atualizarBadgesGlobais, codigoCurto, comBotaoCarregando, esc, fmtBRL, fmtNumInput, parseBRL, toast } from './api.js';
import { carregarClientes } from './clientes.js';
import { criarReservaRapida } from './reservas.js';
import { state } from './state.js';

let buscaTimer;
let buscaIdxAtivo = -1;

export function aoTrocarClienteVenda() {
  const cliId = document.getElementById('v-cliente-id').value;
  const inpAvulso = document.getElementById('v-comprador');
  const chkWrap = document.getElementById('v-salvar-cli-wrap');
  const info = document.getElementById('v-cliente-info');
  const cepInp = document.getElementById('v-me-cep');
  if (cliId) {
    const cli = state.clientesCache.find(c => String(c.id) === cliId);
    inpAvulso.style.display = 'none';
    chkWrap.style.display = 'none';
    info.textContent = cli ? [cli.whatsapp, cli.cidade, cli.observacao].filter(Boolean).join(' • ') : '';
    if (cepInp) cepInp.value = cli?.cep || '';
  } else {
    inpAvulso.style.display = 'inline-block';
    chkWrap.style.display = 'inline-block';
    info.textContent = '';
    if (cepInp && !state.compradorSugeridoMyp?.cep) cepInp.value = '';
  }
  state.melhorEnvioSelecionadoPdv = null;
  const meCot = document.getElementById('v-me-cotacoes');
  if (meCot) meCot.innerHTML = '';
  const meSel = document.getElementById('v-me-selecionado');
  if (meSel) {
    meSel.style.display = 'none';
    meSel.innerHTML = '';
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

function renderizarResultadosBuscaVenda() {
  const box = document.getElementById('v-resultados');
  if (!box) return;
  box.style.display = 'block';
  box.innerHTML = state.resultadosBuscaVenda.map((i, idx) => `
    <div class="pdv-res-item ${idx === buscaIdxAtivo ? 'active' : ''}" data-idx="${idx}" onclick="addCarrinhoIdx(${idx})">
      <div>
        <code>${esc(codigoCurto(i.codigo))}</code> <strong>${esc(i.nome)}</strong>
        <span class="muted">(${esc([i.idioma, i.qualidade, i.raridade].filter(Boolean).join(' / '))}) — ${esc(i.colecao)}</span>
        ${i.observacao ? `<br/><span class="text-amber" style="font-size:11px;">Obs/Pasta: ${esc(i.observacao)}</span>` : ''}
      </div>
      <div class="num"><strong class="text-green">${i.quantidade}x</strong>${(i.qtd_reservada || 0) > 0 ? ` <span class="badge ${(i.qtd_disponivel_visual ?? 0) === 0 ? 'b-red' : 'b-amber'}">Res: ${i.qtd_reservada}</span>` : ''} | ${fmtBRL(i.preco_venda_centavos)}</div>
    </div>
  `).join('') || '<div style="padding:10px;" class="muted">Nada encontrado em estoque.</div>';
}

export function buscarCartasVenda() {
  clearTimeout(buscaTimer);
  const q = document.getElementById('v-busca').value.trim();
  const box = document.getElementById('v-resultados');
  if (q.length < 2) {
    buscaIdxAtivo = -1;
    box.style.display = 'none';
    return;
  }
  buscaTimer = setTimeout(async () => {
    state.resultadosBuscaVenda = await api('/api/estoque/busca?q=' + encodeURIComponent(q));
    buscaIdxAtivo = state.resultadosBuscaVenda.length ? 0 : -1;
    renderizarResultadosBuscaVenda();
  }, 200);
}

export function aoTeclarBuscaVenda(e) {
  const box = document.getElementById('v-resultados');
  const total = state.resultadosBuscaVenda.length;
  if (e.key === 'Escape') {
    if (box) box.style.display = 'none';
    buscaIdxAtivo = -1;
    return;
  }
  if (!total || !box || box.style.display === 'none') return;
  if (e.key === 'ArrowDown') {
    e.preventDefault();
    buscaIdxAtivo = (buscaIdxAtivo + 1) % total;
    renderizarResultadosBuscaVenda();
  } else if (e.key === 'ArrowUp') {
    e.preventDefault();
    buscaIdxAtivo = (buscaIdxAtivo - 1 + total) % total;
    renderizarResultadosBuscaVenda();
  } else if (e.key === 'Enter') {
    e.preventDefault();
    const idx = buscaIdxAtivo >= 0 ? buscaIdxAtivo : 0;
    addCarrinhoIdx(idx);
  }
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
  const buscaEl = document.getElementById('v-busca');
  if (buscaEl) {
    buscaEl.value = '';
    buscaEl.focus();
  }
  document.getElementById('v-resultados').style.display = 'none';
  buscaIdxAtivo = -1;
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
  window.abrirSubTabVenda?.('nova', document.getElementById('subbtn-nova'));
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
  document.getElementById('v-resumo-valores').innerHTML = `
    <div class="row-between"><span>Itens (${totalItens} un.) · Bruto</span><strong>${fmtBRL(subtotal)}</strong></div>
    ${desc > 0 ? `<div class="row-between text-amber"><span>Desconto</span><span>-${fmtBRL(desc)}</span></div>` : ''}
    ${(taxa > 0 || saldoFrete !== 0) ? `<div class="row-between muted"><span>Taxas &amp; Saldo Frete</span><span>${fmtBRL(saldoFrete - taxa)}</span></div>` : ''}
    <div class="row-between" style="margin-top:4px;padding-top:4px;border-top:1px solid var(--border);font-size:15px;">
      <span>Líquido</span><strong class="text-green">${fmtBRL(liq)}</strong>
    </div>
  `;
}

export async function salvarVenda(btn) {
  if (!state.carrinhoVenda.length) return toast('Adicione ao menos uma carta.', true);
  await comBotaoCarregando(btn, async () => {
    const cliVal = document.getElementById('v-cliente-id').value;
    const meSel = state.melhorEnvioSelecionadoPdv;
    const enviarCarrinhoMe = Boolean(meSel && document.getElementById('v-me-enviar-carrinho')?.checked);
    const vendaResp = await api('/api/vendas', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        data: document.getElementById('v-data').value,
        canal: document.getElementById('v-canal').value,
        cliente_id: cliVal ? parseInt(cliVal, 10) : null,
        comprador: document.getElementById('v-comprador').value.trim(),
        salvar_cliente_novo: document.getElementById('v-salvar-cli').checked,
        comprador_dados: !cliVal ? (state.compradorSugeridoMyp || null) : null,
        codigo_rastreio: state.rastreioSugeridoMyp?.codigo_rastreio || '',
        transportadora: meSel?.transportadora || state.rastreioSugeridoMyp?.transportadora || '',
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
    if (enviarCarrinhoMe && vendaResp?.id) {
      try {
        const resCart = await api('/api/envios/melhor-envio/carrinho', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            venda_id: vendaResp.id,
            servico_id: meSel.servico_id,
            transportadora: meSel.transportadora,
            preco_frete_centavos: meSel.preco_centavos,
          }),
        });
        toast(`Etiqueta enviada ao carrinho Melhor Envio (#${resCart.melhor_envio_order_id}).`);
      } catch (err) {
        toast(`Venda #${vendaResp.id} salva, mas falhou ao enviar ao carrinho ME: ${err.message || err}`, true);
      }
    }
    state.carrinhoVenda = [];
    state.compradorSugeridoMyp = null;
    state.rastreioSugeridoMyp = null;
    state.reservaEmConversaoId = null;
    state.melhorEnvioSelecionadoPdv = null;
    const meCep = document.getElementById('v-me-cep');
    if (meCep) meCep.value = '';
    const meCot = document.getElementById('v-me-cotacoes');
    if (meCot) meCot.innerHTML = '';
    const meSelBox = document.getElementById('v-me-selecionado');
    if (meSelBox) {
      meSelBox.style.display = 'none';
      meSelBox.innerHTML = '';
    }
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
    await window.carregarVendas?.();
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
