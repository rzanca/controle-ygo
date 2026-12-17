import { api, atualizarBadgesGlobais, carregarPastas, codigoCurto, comBotaoCarregando, esc, fmtBRL, fmtNumInput, parseBRL, preencherDatalist, toast } from './api.js';
import { abrirEstoqueComPreset, atualizarOpcoesPainelFiltros } from './estoque_filtros.js';
import {
  atualizarIndiceBuscaItem,
  atualizarLinhaEstoque,
  infoCodigoLocal,
  prepararIndicesBuscaEstoque,
  renderizarTabelaEstoque,
} from './estoque_grid.js';
import { analisarRadarPrecos } from './radar_precos.js';
import { atualizarEstadoUltimoUndo, sincronizarSelecaoLoteUI } from './estoque_lote.js';
import { aplicarPresetEmTransicao, carregarPresetSessao, popularOpcoesPreset } from './estoque_preset.js';
import { obterListaOpcoes, state } from './state.js';

export function abrirSubTabEstoque(nome, btn) {
  document.querySelectorAll('#tab-estoque .subtab').forEach(t => t.classList.remove('active'));
  document.getElementById('esub-' + nome).classList.add('active');
  document.querySelectorAll('#tab-estoque .subnav button').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (nome === 'radar' && !state.radarResumo) {
    analisarRadarPrecos();
  }
}

export async function carregarColecoes() {
  state.colecoesCache = await api('/api/colecoes');
  const sel = document.getElementById('est-colecao');
  const jogoFiltro = document.getElementById('est-jogo')?.value || '';
  const colecoesFiltradas = jogoFiltro
    ? state.colecoesCache.filter(c => (c.jogo || 'YGO') === jogoFiltro)
    : state.colecoesCache;
  const atual = sel.value;
  const optGlobal = '<option value="__ALL__">Todas as coleções (em estoque / pendentes)</option>';
  const optsEst = colecoesFiltradas.map(c =>
    `<option value="${c.id}">[${esc(c.jogo || 'YGO')}] ${esc(c.nome_exibicao)} (${c.total_unidades} un.${c.sem_preco ? ` | ${c.sem_preco} s/ preço` : ''})</option>`
  ).join('');
  sel.innerHTML = colecoesFiltradas.length ? (optGlobal + optsEst) : (optGlobal + '<option value="" disabled>Nenhuma coleção neste filtro</option>');
  if (atual === '__ALL__' || (atual && colecoesFiltradas.some(c => String(c.id) === atual))) {
    sel.value = atual;
  } else if (colecoesFiltradas.length) {
    sel.value = String(colecoesFiltradas[0].id);
  } else {
    sel.value = '__ALL__';
  }

  const optsColecoes = state.colecoesCache.map(c => `<option value="${c.id}">${esc(c.nome_exibicao)}</option>`).join('');
  const cpCol = document.getElementById('cp-colecao');
  if (cpCol) cpCol.innerHTML = '<option value="">Sem vínculo de coleção</option>' + optsColecoes;

  const radCol = document.getElementById('rad-colecao');
  if (radCol) {
    const radAtual = radCol.value;
    radCol.innerHTML = '<option value="">Todas as coleções</option>' + optsColecoes;
    if (radAtual && state.colecoesCache.some(c => String(c.id) === radAtual)) radCol.value = radAtual;
  }

  const impCol = document.getElementById('imp-colecao-id');
  if (impCol) {
    const impAtual = impCol.value;
    impCol.innerHTML = '<option value="">Detectar pelo nome do arquivo (MYP)</option>' + optsColecoes;
    if (impAtual && state.colecoesCache.some(c => String(c.id) === impAtual)) impCol.value = impAtual;
  }
}

export async function aoMudarJogoEstoque() {
  await carregarColecoes();
  await carregarItensColecao();
}

export async function carregarItensColecao(opts = {}) {
  const { manterPagina = false, manterScroll = false } = opts || {};
  const wrap = document.getElementById('est-table-wrap');
  const scrollAnterior = manterScroll && wrap ? wrap.scrollTop : 0;
  const colId = document.getElementById('est-colecao').value;
  const isGlobal = colId === '__ALL__';

  const acoesEl = document.getElementById('est-acoes-colecao');
  const precEl = document.getElementById('est-prec-rapida');
  const dicaEl = document.getElementById('est-dica-global');
  if (acoesEl) acoesEl.style.display = isGlobal ? 'none' : 'flex';
  if (precEl) precEl.style.display = isGlobal ? 'none' : 'flex';
  if (dicaEl) dicaEl.style.display = isGlobal ? 'inline-block' : 'none';

  if (!colId) {
    state.itensColecaoAtual = [];
    state.estoqueSelecionados.clear();
    state.estoqueUltimoCheckId = null;
    state.lotePreviewAtual = null;
    renderizarTabelaEstoque(manterPagina);
    if (manterScroll && wrap) wrap.scrollTop = scrollAnterior;
    sincronizarSelecaoLoteUI();
    return;
  }

  state.estoqueSelecionados.clear();
  state.estoqueUltimoCheckId = null;
  state.lotePreviewAtual = null;

  if (isGlobal) {
    const jogoFiltro = document.getElementById('est-jogo')?.value || '';
    const qs = jogoFiltro ? `?jogo=${encodeURIComponent(jogoFiltro)}` : '';
    const data = await api('/api/estoque/global' + qs);
    state.itensColecaoAtual = data.itens || [];
    state.opcoesColecaoAtual = data.opcoes_globais || {};
  } else {
    const data = await api(`/api/colecoes/${colId}/itens`);
    state.itensColecaoAtual = data.itens;
    state.opcoesColecaoAtual = data.colecao.opcoes || {};
  }

  prepararIndicesBuscaEstoque(state.itensColecaoAtual);
  popularOpcoesPreset();
  preencherDatalist('dl-idiomas', state.opcoesColecaoAtual.idiomas || []);
  preencherDatalist('dl-qualidades', state.opcoesColecaoAtual.qualidades || []);
  preencherDatalist('dl-raridades', state.opcoesColecaoAtual.raridades || []);
  carregarPastas();
  atualizarBadgesColecao();
  atualizarOpcoesPainelFiltros();
  renderizarTabelaEstoque(manterPagina);
  if (manterScroll && wrap) wrap.scrollTop = scrollAnterior;
  atualizarEstadoUltimoUndo();
}

export function atualizarBadgesColecao() {
  const totalUn = state.itensColecaoAtual.reduce((s, i) => s + (i.quantidade > 0 ? i.quantidade : 0), 0);
  const semPreco = state.itensColecaoAtual.filter(i => i.quantidade > 0 && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0)).length;
  const pend = state.itensColecaoAtual.filter(i => i.sincronizado_myp === 0 && (i.quantidade > 0 || i.ja_no_myp === 1)).length;
  const bSp = document.getElementById('est-badge-sem-preco');
  const bPd = document.getElementById('est-badge-pendentes');
  bSp.style.display = semPreco > 0 ? 'inline-block' : 'none';
  bSp.textContent = `${semPreco} sem preço`;
  bPd.style.display = pend > 0 ? 'inline-block' : 'none';
  bPd.textContent = `${pend} pendente(s) MYP`;

  const sel = document.getElementById('est-colecao');
  const opt = sel && sel.options[sel.selectedIndex];
  const colObj = state.colecoesCache.find(c => String(c.id) === sel.value);
  if (opt && colObj) {
    colObj.total_unidades = totalUn;
    colObj.sem_preco = semPreco;
    opt.textContent = `${colObj.nome_exibicao} (${totalUn} un.${semPreco ? ` | ${semPreco} s/ preço` : ''})`;
  }
}

export function filtrarSemPrecoColecao() {
  abrirEstoqueComPreset('sem_preco');
}

export function ordenarEstoque(col) {
  if (state.estoqueSort.col === col) {
    state.estoqueSort.dir = state.estoqueSort.dir === 'asc' ? 'desc' : 'asc';
  } else {
    state.estoqueSort.col = col;
    state.estoqueSort.dir = 'asc';
  }
  renderizarTabelaEstoque();
}

export async function alterarQuantidadeItem(id, novaQtd, cellEl = null) {
  const item = state.itensColecaoAtual.find(x => x.id === id);
  if (!item) return false;
  const qtdAtual = item.quantidade || 0;
  const qtdFinal = Math.max(0, parseInt(novaQtd, 10) || 0);
  if (qtdFinal === qtdAtual) return true;
  if (qtdFinal > 0 && qtdAtual === 0 && (item.qtd_mercado || 0) === 0) {
    const info = item._infoCod || infoCodigoLocal(item.codigo);
    if (info.sufixo) {
      const temBaseComMercado = state.itensColecaoAtual.some(x => {
        if (x.id === item.id || (x.qtd_mercado || 0) <= 0) return false;
        const infX = x._infoCod || infoCodigoLocal(x.codigo);
        return !infX.sufixo && infX.baseSemRegiao === info.baseSemRegiao && (!x.colecao_id || !item.colecao_id || x.colecao_id === item.colecao_id);
      });
      if (temBaseComMercado && !confirm(`Atenção: '${codigoCurto(item.codigo)}' tem 0 ofertas no MYP; o mercado está concentrado na carta normal. Deseja adicionar estoque mesmo assim?`)) {
        return false;
      }
    }
  }
  await salvarCampo(id, { quantidade: qtdFinal }, { cellEl });
  return true;
}

export async function alterarQtd(id, delta, cellEl = null) {
  const item = state.itensColecaoAtual.find(x => x.id === id);
  if (!item) return;
  const novaQtd = Math.max(0, (item.quantidade || 0) + delta);
  await alterarQuantidadeItem(id, novaQtd, cellEl);
}

export async function salvarCampo(id, payload, opts = {}) {
  const { cellEl = null, silencioso = true } = opts;
  const colIdx = cellEl ? cellEl.cellIndex : -1;
  const itemAtual = state.itensColecaoAtual.find(x => x.id === id);
  const bodyPayload = (itemAtual && Object.prototype.hasOwnProperty.call(payload, 'quantidade'))
    ? aplicarPresetEmTransicao(itemAtual, payload.quantidade, payload)
    : payload;
  if (cellEl) cellEl.classList.add('cell-saving');
  try {
    const updated = await api(`/api/estoque/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(bodyPayload),
    });
    const idx = state.itensColecaoAtual.findIndex(x => x.id === id);
    if (idx >= 0) {
      Object.assign(state.itensColecaoAtual[idx], updated);
      atualizarIndiceBuscaItem(state.itensColecaoAtual[idx]);
    }
    atualizarBadgesColecao();
    const novaTr = atualizarLinhaEstoque(id);
    atualizarBadgesGlobais();
    if ('observacao' in bodyPayload) carregarPastas();

    const targetCell = (novaTr && colIdx >= 0) ? novaTr.children[colIdx] : cellEl;
    if (targetCell) {
      targetCell.classList.add('cell-saved-ok');
      setTimeout(() => targetCell.classList.remove('cell-saved-ok'), 750);
    }
    if (!silencioso) toast('Salvo');
  } catch (err) {
    if (cellEl && cellEl.isConnected) {
      cellEl.classList.remove('cell-saving');
      cellEl.classList.add('cell-save-err');
      setTimeout(() => cellEl.classList.remove('cell-save-err'), 1200);
    }
    throw err;
  }
}

export async function salvarPreco(id, valStr, opts = {}) {
  const limpo = valStr.trim();
  await salvarCampo(id, limpo === '' ? { limpar_preco: true } : { preco_venda_centavos: parseBRL(limpo) }, opts);
}

export async function aplicarPrecificacaoLote(btn) {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || colId === '__ALL__') return;
  await comBotaoCarregando(btn, async () => {
    const body = {
      base: document.getElementById('prec-base').value,
      percentual: parseFloat(document.getElementById('prec-pct').value || '0'),
      piso_centavos: parseBRL(document.getElementById('prec-piso').value),
      arredondamento_centavos: parseInt(document.getElementById('prec-arred').value, 10),
      escopo: document.getElementById('prec-escopo').value,
    };
    const r = await api(`/api/colecoes/${colId}/precificar-lote`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const extraDesempate = r.desempatados > 0
      ? ` (${r.desempatados} item(ns) irmão(s) receberam +R$ 0,01 automático para evitar bloqueio no MYP)`
      : '';
    toast(`Precificadas: ${r.atualizados}. Sem referência no MYP: ${r.sem_referencia}.${extraDesempate}`);
    await carregarItensColecao({ manterPagina: true, manterScroll: true });
    atualizarBadgesGlobais();
  });
}

export async function exportarMYP(modo) {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || colId === '__ALL__') return;
  const semPreco = state.itensColecaoAtual.filter(i => i.quantidade > 0 && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0)).length;
  if (semPreco > 0 && !confirm(`Existem ${semPreco} carta(s) com estoque e SEM PREÇO definido. Elas serão ignoradas no CSV. Continuar?`)) return;
  const resp = await fetch(`/api/colecoes/${colId}/exportar-myp?modo=${encodeURIComponent(modo)}`);
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    toast(err.detail || `Erro ao exportar CSV (HTTP ${resp.status}).`, true);
    return;
  }
  const blob = await resp.blob();
  const disp = resp.headers.get('content-disposition') || '';
  const match = disp.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : `upload_myp_${modo}.csv`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export async function desempatarPrecosColecao(btn) {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || colId === '__ALL__') return;
  await comBotaoCarregando(btn, async () => {
    const res = await api(`/api/colecoes/${colId}/desempatar-precos`, { method: 'POST' });
    if (res.desempatados > 0) {
      toast(`${res.desempatados} item(ns) irmão(s) receberam +R$ 0,01 para evitar colisão no MYP.`);
      await carregarItensColecao({ manterPagina: true, manterScroll: true });
      atualizarBadgesGlobais();
    } else {
      toast('Nenhuma colisão de preço entre linhas irmãs encontrada nesta coleção.');
    }
  });
}

export async function marcarSincronizado() {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || colId === '__ALL__' || !confirm('Confirmar que o último CSV já foi enviado com sucesso no MYP?')) return;
  await api(`/api/colecoes/${colId}/marcar-sincronizado`, { method: 'POST' });
  toast('Coleção marcada como sincronizada.');
  await carregarItensColecao();
  atualizarBadgesGlobais();
}

function preencherSelectModal(elId, chaveOpcoes, valorSelecionado) {
  const el = document.getElementById(elId);
  const lista = obterListaOpcoes(chaveOpcoes, valorSelecionado);
  const alvo = String(valorSelecionado || '').trim().toLowerCase();
  el.innerHTML = lista.map(op =>
    `<option value="${esc(op)}" ${op.toLowerCase() === alvo ? 'selected' : ''}>${esc(op)}</option>`
  ).join('');
}

export function abrirModalVar(itemId) {
  const item = state.itensColecaoAtual.find(x => x.id === itemId);
  if (!item) return;
  const preset = carregarPresetSessao();
  const avisoEl = document.getElementById('mv-preset-aviso');
  document.getElementById('mv-cat-id').value = item.catalogo_id;
  document.getElementById('mv-titulo').textContent = `${codigoCurto(item.codigo)} — ${item.nome}`;
  if (preset.ativo) {
    preencherSelectModal('mv-idioma', 'idiomas', preset.idioma || item.idioma || 'PT');
    preencherSelectModal('mv-qualidade', 'qualidades', preset.qualidade || item.qualidade || 'NM - Quase nova');
    preencherSelectModal('mv-status', 'status', preset.status || item.status || 'Vender');
    const precoSugerido = (preset.sugerirMinMyp && (item.min_preco_centavos || 0) > 0)
      ? fmtNumInput(Math.max(preset.pisoCentavos || 50, item.min_preco_centavos))
      : '';
    document.getElementById('mv-preco').value = precoSugerido;
    document.getElementById('mv-obs').value = String(preset.observacao || '').trim();
    if (avisoEl) avisoEl.style.display = 'block';
  } else {
    preencherSelectModal('mv-idioma', 'idiomas', item.idioma || 'PT');
    preencherSelectModal('mv-qualidade', 'qualidades', item.qualidade || 'NM - Quase nova');
    preencherSelectModal('mv-status', 'status', item.status || 'Vender');
    document.getElementById('mv-preco').value = '';
    document.getElementById('mv-obs').value = '';
    if (avisoEl) avisoEl.style.display = 'none';
  }
  document.getElementById('mv-qtd').value = '1';

  const sel = document.getElementById('mv-raridade-sel');
  const daCarta = item.raridades_possiveis || [];
  const daColecao = state.opcoesColecaoAtual.raridades || [];
  const ja = new Set();
  let html = '';
  if (daCarta.length) {
    html += '<optgroup label="Raridades desta carta (Yugipedia)">';
    const prox = daCarta.find(r => r !== item.raridade) || daCarta[0];
    daCarta.forEach(r => { ja.add(r); html += `<option value="${esc(r)}" ${r === prox ? 'selected' : ''}>${esc(r)}</option>`; });
    html += '</optgroup>';
  }
  const resto = daColecao.filter(r => !ja.has(r));
  if (resto.length) {
    html += '<optgroup label="Outras da coleção">';
    resto.forEach(r => { html += `<option value="${esc(r)}">${esc(r)}</option>`; });
    html += '</optgroup>';
  }
  if (!html) html = `<option value="${esc(item.raridade || '')}">${esc(item.raridade || 'Padrão')}</option>`;
  sel.innerHTML = html;
  document.getElementById('modal-var').style.display = 'flex';
  verificarColisaoModalVar();
}

function obterIrmasColisaoModalVar() {
  const catId = parseInt(document.getElementById('mv-cat-id')?.value || '0', 10);
  const idioma = String(document.getElementById('mv-idioma')?.value || '').trim().toLowerCase();
  const qualidade = String(document.getElementById('mv-qualidade')?.value || '').trim().toLowerCase();
  const raridade = String(document.getElementById('mv-raridade-sel')?.value || '').trim().toLowerCase();
  const status = String(document.getElementById('mv-status')?.value || '').trim().toLowerCase();
  return state.itensColecaoAtual.filter(x =>
    x.catalogo_id === catId &&
    (x.quantidade || 0) > 0 &&
    String(x.idioma || '').trim().toLowerCase() === idioma &&
    String(x.qualidade || '').trim().toLowerCase() === qualidade &&
    String(x.raridade || '').trim().toLowerCase() === raridade &&
    String(x.status || '').trim().toLowerCase() === status
  );
}

export function verificarColisaoModalVar() {
  const box = document.getElementById('mv-colisao-box');
  if (!box) return;
  const irmas = obterIrmasColisaoModalVar();
  if (!irmas.length) {
    box.style.display = 'none';
    box.innerHTML = '';
    return;
  }

  const principal = irmas[0];
  const precoStr = document.getElementById('mv-preco')?.value.trim() || '';
  const precoDigitado = precoStr ? parseBRL(precoStr) : 0;
  const mesmoPreco = precoDigitado <= 0 || irmas.some(x => (x.preco_venda_centavos || 0) === precoDigitado);

  const precoLabel = principal.preco_venda_centavos > 0 ? fmtBRL(principal.preco_venda_centavos) : 'sem preço';
  const pastaLabel = principal.observacao ? ` · Pasta: <strong>${esc(principal.observacao)}</strong>` : '';
  const btnDesempate = mesmoPreco
    ? `<button type="button" class="btn btn-amber btn-sm" onclick="sugerirPrecoDesempateVar()">Ajustar preço p/ +R$ 0,01</button>`
    : '';

  box.style.display = 'block';
  box.innerHTML = `
    <div style="color:#fbbf24;margin-bottom:6px;">
      <strong>Variante já cadastrada:</strong> ${principal.quantidade}x por <strong>${precoLabel}</strong>${pastaLabel}
    </div>
    <div class="row" style="gap:6px;flex-wrap:wrap;">
      <button type="button" class="btn btn-green btn-sm" onclick="somarNaVarianteExistente(${principal.id})">Somar na linha existente</button>
      ${btnDesempate}
    </div>
  `;
}

export function sugerirPrecoDesempateVar() {
  const irmas = obterIrmasColisaoModalVar();
  if (!irmas.length) return;
  const usados = new Set(irmas.map(x => x.preco_venda_centavos || 0).filter(p => p > 0));
  const precoAtualStr = document.getElementById('mv-preco')?.value.trim() || '';
  const baseDigitada = precoAtualStr ? parseBRL(precoAtualStr) : 0;
  const baseIrma = irmas[0].preco_venda_centavos || 0;
  let candidato = (baseDigitada > 0 ? baseDigitada : baseIrma) + 1;
  if (candidato <= 0) candidato = 50;
  while (usados.has(candidato)) candidato += 1;
  document.getElementById('mv-preco').value = fmtNumInput(candidato);
  verificarColisaoModalVar();
}

export async function somarNaVarianteExistente(existenteId) {
  const item = state.itensColecaoAtual.find(x => x.id === existenteId);
  if (!item) return;
  const qtdAdd = Math.max(0, parseInt(document.getElementById('mv-qtd')?.value || '0', 10) || 0);
  const obsNova = document.getElementById('mv-obs')?.value.trim() || '';
  const obsAtual = String(item.observacao || '').trim();
  let obsFinal = obsAtual;
  if (obsNova) {
    const partes = obsAtual ? obsAtual.split('|').map(s => s.trim()).filter(Boolean) : [];
    if (!partes.includes(obsNova)) partes.push(obsNova);
    obsFinal = partes.join(' | ');
  }

  await api(`/api/estoque/${existenteId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      quantidade: (item.quantidade || 0) + qtdAdd,
      observacao: obsFinal,
    }),
  });
  fecharModalVar();
  toast(`Somado +${qtdAdd} na linha existente.`);
  await carregarItensColecao({ manterPagina: true, manterScroll: true });
  atualizarBadgesGlobais();
}

export async function confirmarNovaVariante() {
  const precoStr = document.getElementById('mv-preco').value.trim();
  const precoCentavos = precoStr ? parseBRL(precoStr) : null;
  const irmas = obterIrmasColisaoModalVar();
  if (irmas.length) {
    const colide = irmas.some(x => {
      const pIrma = x.preco_venda_centavos || 0;
      const pNovo = precoCentavos || 0;
      return pIrma === pNovo;
    });
    if (colide) {
      toast('Já existe uma linha irmã com o mesmo preço. Use "Somar na linha existente" ou ajuste o preço (+R$ 0,01).', true);
      return;
    }
  }
  await api('/api/estoque', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      catalogo_id: parseInt(document.getElementById('mv-cat-id').value, 10),
      idioma: document.getElementById('mv-idioma').value,
      qualidade: document.getElementById('mv-qualidade').value,
      raridade: document.getElementById('mv-raridade-sel').value,
      status: document.getElementById('mv-status').value,
      quantidade: parseInt(document.getElementById('mv-qtd').value || '0', 10),
      preco_venda_centavos: precoCentavos,
      observacao: document.getElementById('mv-obs').value.trim(),
    }),
  });
  fecharModalVar();
  toast('Variante adicionada.');
  await carregarItensColecao({ manterPagina: true, manterScroll: true });
  atualizarBadgesGlobais();
}

export function fecharModalVar() {
  document.getElementById('modal-var').style.display = 'none';
}

export async function importarLogSyncRapido(inputEl) {
  if (!inputEl.files?.length) return;
  const colId = document.getElementById('est-colecao').value || '';
  const fd = new FormData();
  fd.append('file', inputEl.files[0]);
  fd.append('colecao_id_manual', colId);
  fd.append('colecao_slug_manual', '');
  try {
    const res = await api('/api/importar/csv', { method: 'POST', body: fd });
    toast(res.mensagem || 'Log processado.');
    await carregarColecoes();
    await carregarItensColecao();
    atualizarBadgesGlobais();
  } finally {
    inputEl.value = '';
  }
}
