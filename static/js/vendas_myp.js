import { api, comBotaoCarregando, esc, fmtNumInput, toast } from './api.js';
import { state } from './state.js';
import { alternarCanalVenda, aoTrocarClienteVenda, atualizarResumoVenda, renderCarrinho } from './vendas_pdv.js';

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

export function aplicarPedidoMypResolvidoNaVenda(res) {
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

  state.rastreioSugeridoMyp = res.rastreio || null;
  if (res.cliente_match?.id) {
    state.compradorSugeridoMyp = null;
    document.getElementById('v-cliente-id').value = String(res.cliente_match.id);
    aoTrocarClienteVenda();
    const cli = state.clientesCache.find(c => String(c.id) === String(res.cliente_match.id));
    const cepInp = document.getElementById('v-me-cep');
    if (cepInp) cepInp.value = res.comprador_sugerido?.cep || cli?.cep || '';
  } else {
    state.compradorSugeridoMyp = res.comprador_sugerido || null;
    document.getElementById('v-cliente-id').value = '';
    aoTrocarClienteVenda();
    document.getElementById('v-comprador').value = res.comprador_sugerido?.nome || res.comprador_sugerido?.apelido_myp || '';
    document.getElementById('v-salvar-cli').checked = true;
    const cepInp = document.getElementById('v-me-cep');
    if (cepInp) cepInp.value = res.comprador_sugerido?.cep || '';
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
    aplicarPedidoMypResolvidoNaVenda(res);
  });
}
