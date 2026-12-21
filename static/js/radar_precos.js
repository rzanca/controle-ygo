import { api, atualizarBadgesGlobais, codigoCurto, comBotaoCarregando, esc, fmtBRL, fmtNumInput, parseBRL, toast } from './api.js';
import { state } from './state.js';

function obterItensVisiveisRadar() {
  const tipo = document.getElementById('rad-tipo')?.value || '';
  return state.radarItens.filter(i => !tipo || i.alerta === tipo);
}

function atualizarContadorSelecao() {
  const visiveis = obterItensVisiveisRadar();
  const selVisiveis = visiveis.filter(i => state.radarSelecionados.has(i.id)).length;
  const el = document.getElementById('rad-sel-count');
  if (el) el.textContent = `${state.radarSelecionados.size} selecionado(s)`;
  const chkAll = document.getElementById('rad-check-all');
  if (chkAll) chkAll.checked = visiveis.length > 0 && selVisiveis === visiveis.length;
}

export async function analisarRadarPrecos(btn = null) {
  const executar = async () => {
    const abaixo = document.getElementById('rad-abaixo').value || '10';
    const acima = document.getElementById('rad-acima').value || '30';
    const colId = document.getElementById('rad-colecao').value || '';
    const params = new URLSearchParams({ abaixo_pct: abaixo, acima_pct: acima });
    if (colId) params.set('colecao_id', colId);

    const data = await api(`/api/estoque/radar-precos?${params.toString()}`);
    state.radarItens = data.itens || [];
    state.radarResumo = data.resumo || null;
    const idsValidos = new Set(state.radarItens.map(i => i.id));
    state.radarSelecionados = new Set([...state.radarSelecionados].filter(id => idsValidos.has(id)));
    renderizarTabelaRadar();
  };

  if (btn) await comBotaoCarregando(btn, executar);
  else await executar();
}

export function renderizarTabelaRadar() {
  const r = state.radarResumo;
  const resumoEl = document.getElementById('rad-resumo');
  if (resumoEl && r) {
    resumoEl.innerHTML = `
      <span>Analisados: <strong>${r.total_analisados}</strong></span>
      <span>Com Livro: <strong style="color:#38bdf8;">${r.qtd_com_livro || 0}</strong></span>
      <span>Abaixo (Prejuízo): <strong style="color:#f87171;">${r.qtd_abaixo}</strong></span>
      <span>Spike (+30%): <strong style="color:#f87171;">${r.qtd_spike || 0}</strong></span>
      <span>Acima (Encalhe): <strong style="color:#fbbf24;">${r.qtd_acima}</strong></span>
      <span>Baixa liq.: <strong style="color:#fbbf24;">${r.qtd_baixa_liquidez || 0}</strong></span>
      <span>Defasagem abaixo: <strong style="color:#f87171;">${fmtBRL(r.diferenca_potencial_centavos)}</strong></span>
    `;
  }

  const visiveis = obterItensVisiveisRadar();
  const tbody = document.getElementById('rad-tbody');
  if (!visiveis.length) {
    tbody.innerHTML = '<tr><td colspan="11" class="muted" style="text-align:center;padding:16px;">Nenhuma carta fora dos limiares configurados.</td></tr>';
    atualizarContadorSelecao();
    return;
  }

  tbody.innerHTML = visiveis.map(i => {
    const checked = state.radarSelecionados.has(i.id) ? 'checked' : '';
    const isAbaixo = i.alerta === 'ABAIXO';
    const isSpike = i.alerta === 'SPIKE';
    const alertaBadge = isAbaixo
      ? '<span class="badge b-red">ABAIXO</span>'
      : (isSpike ? '<span class="badge b-red">SPIKE</span>' : '<span class="badge b-amber">ACIMA</span>');
    const diffStr = `${i.diff_pct > 0 ? '+' : ''}${Number(i.diff_pct).toFixed(1)}%`;
    const pend = i.sincronizado_myp === 0 && (i.quantidade > 0 || i.ja_no_myp === 1);
    const syncBadge = pend
      ? '<span class="badge b-amber">Pend.</span>'
      : (i.ja_no_myp ? '<span class="badge b-green">OK</span>' : '<span class="muted">—</span>');
    const fonteCor = i.fonte_ref === 'LIVRO' ? '#38bdf8' : '#94a3b8';
    const refVal = i.ref_centavos || i.min_preco_centavos;
    const liqTag = i.baixa_liquidez ? ' <span class="badge b-amber" title="Poucas ofertas no livro">Baixa Liq.</span>' : '';
    const spikeTag = (i.spike_pct !== null && i.spike_pct !== undefined && i.spike_pct >= 30) ? ` <span class="badge b-red">+${i.spike_pct}%</span>` : '';

    const ligaBtn = (i.colecao_jogo || 'YGO') !== 'PKM'
      ? ` <button type="button" class="btn btn-ghost btn-sm" title="Consultar preço na LigaYugioh" data-nome="${esc(i.nome)}" data-cod="${esc(i.codigo)}" onclick="abrirConsultaLigaYugioh(this.dataset.nome, this.dataset.cod)">Liga</button>`
      : '';

    return `<tr data-id="${i.id}">
      <td style="text-align:center;"><input type="checkbox" ${checked} onchange="alternarSelecaoRadar(${i.id}, this.checked)" /></td>
      <td class="nowrap"><code title="${esc(i.codigo)}">${esc(codigoCurto(i.codigo))}</code></td>
      <td class="carta-col">
        <div><strong>${esc(i.nome)}</strong> <span class="badge" style="background:#1e293b;color:#94a3b8;border:1px solid #334155;">${esc(i.colecao_nome)}</span>${liqTag}${spikeTag}</div>
        <div class="muted" style="font-size:11px;">${esc(i.variante)}</div>
      </td>
      <td class="muted">${esc(i.observacao || '—')}</td>
      <td style="text-align:center;"><strong>${i.quantidade}</strong></td>
      <td class="num muted"><div>${fmtBRL(refVal)}</div><div style="font-size:10px;color:${fonteCor};">${esc(i.fonte_label || 'Cat. Mín')}</div></td>
      <td class="num muted">${fmtBRL(i.med_preco_centavos)}</td>
      <td class="num"><input type="text" value="${fmtNumInput(i.preco_venda_centavos)}" style="width:74px;text-align:right;font-weight:700;" onchange="salvarPrecoRadar(${i.id}, this.value)" /></td>
      <td class="num" style="font-weight:700;color:${isAbaixo || isSpike ? '#f87171' : '#fbbf24'};">${diffStr}</td>
      <td>${alertaBadge}</td>
      <td class="nowrap">${syncBadge}${ligaBtn}</td>
    </tr>`;
  }).join('');

  atualizarContadorSelecao();
}

export function alternarSelecaoRadar(id, checked) {
  if (checked) state.radarSelecionados.add(id);
  else state.radarSelecionados.delete(id);
  atualizarContadorSelecao();
}

export function marcarTodosRadar(marcar) {
  const visiveis = obterItensVisiveisRadar();
  visiveis.forEach(i => {
    if (marcar) state.radarSelecionados.add(i.id);
    else state.radarSelecionados.delete(i.id);
  });
  renderizarTabelaRadar();
}

export async function salvarPrecoRadar(id, valStr) {
  const limpo = valStr.trim();
  const payload = limpo === '' ? { limpar_preco: true } : { preco_venda_centavos: parseBRL(limpo) };
  await api(`/api/estoque/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  toast('Preço atualizado e marcado como pendente MYP.');
  await analisarRadarPrecos();
  atualizarBadgesGlobais();
}

export async function aplicarReprecificacaoRadar(btn) {
  const ids = [...state.radarSelecionados];
  if (!ids.length) {
    toast('Selecione ao menos um item no radar.', true);
    return;
  }
  await comBotaoCarregando(btn, async () => {
    const body = {
      itens_ids: ids,
      base: document.getElementById('rad-base').value,
      percentual: parseFloat(document.getElementById('rad-pct').value || '0'),
      piso_centavos: parseBRL(document.getElementById('rad-piso').value),
      arredondamento_centavos: parseInt(document.getElementById('rad-arred').value, 10),
    };
    const r = await api('/api/estoque/reprecificar-selecionados', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const extraDesempate = r.desempatados > 0
      ? ` (${r.desempatados} item(ns) irmão(s) receberam +R$ 0,01 automático para evitar bloqueio no MYP)`
      : '';
    toast(`Reprecificadas: ${r.atualizados}. Sem referência: ${r.sem_referencia}.${extraDesempate}`);
    state.radarSelecionados.clear();
    await analisarRadarPrecos();
    atualizarBadgesGlobais();
  });
}
