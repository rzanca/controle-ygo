import { api, atualizarBadgesGlobais, codigoCurto, comBotaoCarregando, esc, fmtBRL, parseBRL, toast } from './api.js';
import { carregarItensColecao } from './estoque.js';
import { atualizarEstadoUltimoUndo } from './estoque_lote.js';

let previewItens = [];
let previewSelecionados = new Set();
let configPrecCache = null;

function coletarParamsPrecificacaoLote() {
  const maxQuedaRaw = (document.getElementById('prec-max-queda')?.value || '').trim();
  const maxQueda = maxQuedaRaw === '' ? null : parseFloat(maxQuedaRaw);
  return {
    base: document.getElementById('prec-base').value,
    percentual: parseFloat(document.getElementById('prec-pct').value || '0'),
    piso_centavos: parseBRL(document.getElementById('prec-piso').value),
    arredondamento_centavos: parseInt(document.getElementById('prec-arred').value, 10),
    escopo: document.getElementById('prec-escopo').value,
    ignorar_multi_raridade: !!document.getElementById('prec-ignorar-multi')?.checked,
    ignorar_raridade_premium: !!document.getElementById('prec-ignorar-premium')?.checked,
    preservar_manuais: !!document.getElementById('prec-preservar-manuais')?.checked,
    max_queda_pct: Number.isFinite(maxQueda) ? maxQueda : null,
    usar_tiers: !!document.getElementById('prec-usar-tiers')?.checked,
  };
}

function renderizarBadgeStatusPreview(status) {
  if (status === 'APLICAR') return '<span class="badge b-green">APLICAR</span>';
  if (status === 'BLOQUEADO_MULTI_RARIDADE') return '<span class="badge b-amber">MULTI-RAR.</span>';
  if (status === 'BLOQUEADO_RARIDADE_PREMIUM') return '<span class="badge b-purple">PREMIUM</span>';
  if (status === 'BLOQUEADO_QUEDA') return '<span class="badge b-red">QUEDA!</span>';
  if (status === 'REVISAO_MANUAL') return '<span class="badge b-amber">MANUAL</span>';
  return '<span class="badge">SEM REF</span>';
}

function atualizarContadorPreviewPrec() {
  const el = document.getElementById('prec-prev-sel-count');
  if (el) el.textContent = `${previewSelecionados.size} item(ns) marcado(s) para aplicar`;
}

function renderizarTabelaPreviewPrec(res) {
  const r = res.resumo || {};
  const resumoEl = document.getElementById('prec-prev-resumo');
  if (resumoEl) {
    resumoEl.innerHTML = `
      <span>Avaliados: <strong>${r.total_avaliados || 0}</strong></span>
      <span>Prontos: <strong style="color:#4ade80;">${r.a_aplicar || 0}</strong></span>
      <span>Multi-rar. pulados: <strong style="color:#fbbf24;">${r.pulados_multi_raridade || 0}</strong></span>
      <span>Queda bloq.: <strong style="color:#f87171;">${r.pulados_queda || 0}</strong></span>
      <span>Manuais preserv.: <strong>${r.pulados_manuais || 0}</strong></span>
      <span>Rev. manual: <strong style="color:#fbbf24;">${r.revisao_manual || 0}</strong></span>
      <span>Sem ref.: <strong>${r.sem_referencia || 0}</strong></span>
    `;
  }

  const tbody = document.getElementById('prec-prev-tbody');
  if (!tbody) return;
  if (!previewItens.length) {
    tbody.innerHTML = '<tr><td colspan="10" class="muted" style="text-align:center;padding:16px;">Nenhum item elegível para este escopo.</td></tr>';
    atualizarContadorPreviewPrec();
    return;
  }

  tbody.innerHTML = previewItens.map(it => {
    const podeAplicar = it.novo_preco_centavos && it.novo_preco_centavos > 0;
    const checked = previewSelecionados.has(it.id) ? 'checked' : '';
    const disabled = podeAplicar ? '' : 'disabled';
    const fonteCor = it.fonte_ref === 'LIVRO' ? '#38bdf8' : (it.fonte_ref === 'CATALOGO' ? '#94a3b8' : '#f87171');
    const liqTag = it.liquido_estimado_centavos ? `<div class="muted" style="font-size:10px;">Líq ~${fmtBRL(it.liquido_estimado_centavos)}</div>` : '';
    const varStr = it.variacao_pct !== null && it.variacao_pct !== undefined
      ? `<span style="color:${it.variacao_pct < 0 ? '#f87171' : '#4ade80'};">${it.variacao_pct > 0 ? '+' : ''}${Number(it.variacao_pct).toFixed(1)}%</span>`
      : '<span class="muted">—</span>';
    const extraLiq = it.baixa_liquidez ? ' <span class="badge b-amber" title="2 ou menos ofertas no livro">Baixa Liq.</span>' : '';
    const extraSpike = (it.spike_pct !== null && it.spike_pct >= 30) ? ` <span class="badge b-red" title="Alta de ${it.spike_pct}% desde última coleta">SPIKE</span>` : '';

    return `<tr>
      <td style="text-align:center;"><input type="checkbox" ${checked} ${disabled} onchange="alternarItemPreviewPrec(${it.id}, this.checked)" /></td>
      <td class="nowrap"><code>${esc(codigoCurto(it.codigo))}</code></td>
      <td>
        <div><strong>${esc(it.nome)}</strong>${extraLiq}${extraSpike}</div>
        <div class="muted" style="font-size:11px;">${esc(it.variante)}${it.tier_nome ? ` · ${esc(it.tier_nome)}` : ''}</div>
      </td>
      <td style="text-align:center;">${it.quantidade}</td>
      <td class="num muted">${it.preco_atual_centavos ? fmtBRL(it.preco_atual_centavos) : '—'}</td>
      <td class="num">
        <div>${it.ref_centavos ? fmtBRL(it.ref_centavos) : '—'}</div>
        <div style="font-size:10px;color:${fonteCor};">${esc(it.fonte_label || '')}</div>
      </td>
      <td class="num"><strong>${it.novo_preco_centavos ? fmtBRL(it.novo_preco_centavos) : '—'}</strong>${liqTag}</td>
      <td class="num">${varStr}</td>
      <td>${renderizarBadgeStatusPreview(it.status)}</td>
      <td class="muted" style="font-size:11px;">${esc(it.motivo || 'OK')}</td>
    </tr>`;
  }).join('');

  atualizarContadorPreviewPrec();
}

export async function abrirPreviewPrecificacaoLote(btn = null) {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || colId === '__ALL__') {
    toast('Selecione uma coleção específica para precificar em lote.', true);
    return;
  }
  const exec = async () => {
    const body = coletarParamsPrecificacaoLote();
    const res = await api(`/api/colecoes/${colId}/precificar-lote/preview`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    previewItens = res.itens || [];
    previewSelecionados = new Set(
      previewItens.filter(it => it.status === 'APLICAR' && it.novo_preco_centavos > 0).map(it => it.id)
    );
    document.getElementById('modal-prec-preview').style.display = 'flex';
    renderizarTabelaPreviewPrec(res);
  };
  if (btn) await comBotaoCarregando(btn, exec);
  else await exec();
}

export function fecharModalPreviewPrec() {
  const el = document.getElementById('modal-prec-preview');
  if (el) el.style.display = 'none';
}

export function alternarItemPreviewPrec(id, checked) {
  if (checked) previewSelecionados.add(id);
  else previewSelecionados.delete(id);
  atualizarContadorPreviewPrec();
}

export function marcarTodosPreviewPrec(marcar) {
  previewSelecionados.clear();
  if (marcar) {
    previewItens.filter(it => it.novo_preco_centavos > 0).forEach(it => previewSelecionados.add(it.id));
  }
  renderizarTabelaPreviewPrec({
    resumo: {
      total_avaliados: previewItens.length,
      a_aplicar: previewItens.filter(i => i.status === 'APLICAR').length,
      pulados_multi_raridade: previewItens.filter(i => i.status === 'BLOQUEADO_MULTI_RARIDADE').length,
      pulados_queda: previewItens.filter(i => i.status === 'BLOQUEADO_QUEDA').length,
      pulados_manuais: 0,
      revisao_manual: previewItens.filter(i => i.status === 'REVISAO_MANUAL').length,
      sem_referencia: previewItens.filter(i => i.status === 'SEM_REFERENCIA').length,
    },
  });
}

export async function confirmarPrecificacaoLotePreview(btn) {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || colId === '__ALL__') return;
  const ids = [...previewSelecionados];
  if (!ids.length) {
    toast('Nenhum item selecionado para aplicar.', true);
    return;
  }
  await comBotaoCarregando(btn, async () => {
    const body = { ...coletarParamsPrecificacaoLote(), itens_ids_permitidos: ids };
    const r = await api(`/api/colecoes/${colId}/precificar-lote`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    fecharModalPreviewPrec();
    const extraDesempate = r.desempatados > 0
      ? ` (${r.desempatados} irmão(s) receberam +R$ 0,01)`
      : '';
    toast(`Precificadas: ${r.atualizados}.${extraDesempate} Undo disponível.`);
    await carregarItensColecao({ manterPagina: true, manterScroll: true });
    atualizarBadgesGlobais();
    atualizarEstadoUltimoUndo();
  });
}

export async function abrirModalConfigPrecificacao() {
  const cfg = await api('/api/precificacao/config');
  configPrecCache = cfg;
  document.getElementById('pcfg-apelido').value = cfg.meu_apelido_myp || '';
  document.getElementById('pcfg-taxa').value = cfg.taxa_myp_pct ?? 11;
  document.getElementById('pcfg-max-queda').value = cfg.max_queda_pct ?? 25;
  document.getElementById('pcfg-fator-sp').value = cfg.fator_qualidade?.SP ?? 0.85;
  document.getElementById('pcfg-fator-played').value = cfg.fator_qualidade?.PLAYED ?? 0.70;
  document.getElementById('pcfg-fator-idi').value = cfg.fator_idioma_outros ?? 0.90;
  document.getElementById('pcfg-prem-ygo').value = (cfg.raridades_premium_ygo || []).join(', ');
  document.getElementById('pcfg-prem-pkm').value = (cfg.raridades_premium_pkm || []).join(', ');
  document.getElementById('pcfg-bloquear-multi').checked = !!cfg.bloquear_multi_raridade;
  document.getElementById('pcfg-preservar-manuais').checked = !!cfg.preservar_manuais;
  document.getElementById('modal-prec-config').style.display = 'flex';
}

export function fecharModalConfigPrecificacao() {
  const el = document.getElementById('modal-prec-config');
  if (el) el.style.display = 'none';
}

export async function salvarConfigPrecificacao(btn) {
  await comBotaoCarregando(btn, async () => {
    const parseLista = (str) => str.split(',').map(s => s.trim()).filter(Boolean);
    const payload = {
      ...(configPrecCache || {}),
      meu_apelido_myp: document.getElementById('pcfg-apelido').value.trim(),
      taxa_myp_pct: parseFloat(document.getElementById('pcfg-taxa').value || '11'),
      max_queda_pct: parseFloat(document.getElementById('pcfg-max-queda').value || '25'),
      fator_qualidade: {
        NM: 1.0,
        SP: parseFloat(document.getElementById('pcfg-fator-sp').value || '0.85'),
        PLAYED: parseFloat(document.getElementById('pcfg-fator-played').value || '0.70'),
      },
      fator_idioma_outros: parseFloat(document.getElementById('pcfg-fator-idi').value || '0.90'),
      raridades_premium_ygo: parseLista(document.getElementById('pcfg-prem-ygo').value),
      raridades_premium_pkm: parseLista(document.getElementById('pcfg-prem-pkm').value),
      bloquear_multi_raridade: document.getElementById('pcfg-bloquear-multi').checked,
      preservar_manuais: document.getElementById('pcfg-preservar-manuais').checked,
    };
    await api('/api/precificacao/config', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const elQueda = document.getElementById('prec-max-queda');
    if (elQueda) elQueda.value = String(payload.max_queda_pct);
    const elMulti = document.getElementById('prec-ignorar-multi');
    if (elMulti) elMulti.checked = !!payload.bloquear_multi_raridade;
    const elMan = document.getElementById('prec-preservar-manuais');
    if (elMan) elMan.checked = !!payload.preservar_manuais;
    fecharModalConfigPrecificacao();
    toast('Regras de precificação salvas.');
  });
}

export async function exportarFilaCotacao(btn) {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || colId === '__ALL__') {
    toast('Selecione uma coleção específica para exportar a fila.', true);
    return;
  }
  await comBotaoCarregando(btn, async () => {
    const resp = await fetch(`/api/colecoes/${colId}/fila-cotacao?modo=inteligente&min_preco_centavos=200&formato=json`);
    if (!resp.ok) {
      toast('Erro ao gerar fila de cotação.', true);
      return;
    }
    const data = await resp.json();
    if (!data.total) {
      toast('Nenhuma carta relevante (multi-raridade ou ≥ R$ 2,00) com estoque nesta coleção.');
      return;
    }
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `fila_cotacao_${data.colecao_slug}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast(`Fila exportada com ${data.total} carta(s). Carregue em "Cotar Livro (Fila)" no MYP.`);
  });
}

export function abrirModalImportarLivroMyp() {
  document.getElementById('livro-json-input').value = '';
  document.getElementById('modal-importar-livro-myp').style.display = 'flex';
}

export function fecharModalImportarLivroMyp() {
  const el = document.getElementById('modal-importar-livro-myp');
  if (el) el.style.display = 'none';
}

export async function lerClipboardLivroMyp() {
  try {
    const txt = await navigator.clipboard.readText();
    document.getElementById('livro-json-input').value = txt;
    toast('JSON colado da área de transferência.');
  } catch (_err) {
    toast('Permissão de clipboard bloqueada; cole com Ctrl+V.', true);
  }
}

export async function importarLivroMypJson(btn) {
  const bruto = document.getElementById('livro-json-input').value.trim();
  if (!bruto) {
    toast('Cole o JSON copiado da página da carta no MYP.', true);
    return;
  }
  await comBotaoCarregando(btn, async () => {
    let payload;
    try {
      payload = JSON.parse(bruto);
    } catch (_err) {
      toast('JSON inválido.', true);
      return;
    }
    const colId = document.getElementById('est-colecao').value;
    if (colId && colId !== '__ALL__' && !payload.colecao_id) {
      payload.colecao_id = parseInt(colId, 10);
    }
    const res = await api('/api/importar/livro-ofertas-json', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    fecharModalImportarLivroMyp();
    toast(res.mensagem || 'Livro de ofertas importado.');
  });
}
