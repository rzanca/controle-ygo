import { api, atualizarBadgesGlobais, carregarPastas, codigoCurto, comBotaoCarregando, esc, fmtBRL, fmtNumInput, parseBRL, preencherDatalist, toast } from './api.js';
import { analisarRadarPrecos } from './radar_precos.js';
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
  const atual = sel.value;
  const optGlobal = '<option value="__ALL__">Todas as coleções (em estoque / pendentes)</option>';
  const optsEst = state.colecoesCache.map(c =>
    `<option value="${c.id}">${esc(c.nome_exibicao)} (${c.total_unidades} un.${c.sem_preco ? ` | ${c.sem_preco} s/ preço` : ''})</option>`
  ).join('');
  sel.innerHTML = state.colecoesCache.length ? (optGlobal + optsEst) : (optGlobal + '<option value="" disabled>Nenhuma coleção importada</option>');
  if (atual === '__ALL__' || (atual && state.colecoesCache.some(c => String(c.id) === atual))) {
    sel.value = atual;
  } else if (state.colecoesCache.length) {
    sel.value = String(state.colecoesCache[0].id);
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

export async function carregarItensColecao() {
  const colId = document.getElementById('est-colecao').value;
  const isGlobal = colId === '__ALL__';

  const acoesEl = document.getElementById('est-acoes-colecao');
  const precEl = document.getElementById('est-prec-rapida');
  const dicaEl = document.getElementById('est-dica-global');
  if (acoesEl) acoesEl.style.display = isGlobal ? 'none' : 'flex';
  if (precEl) precEl.style.display = isGlobal ? 'none' : 'flex';
  if (dicaEl) dicaEl.style.display = isGlobal ? 'inline-block' : 'none';

  if (!colId) {
    document.getElementById('est-tbody').innerHTML = '';
    return;
  }

  if (isGlobal) {
    const data = await api('/api/estoque/global');
    state.itensColecaoAtual = data.itens || [];
    state.opcoesColecaoAtual = data.opcoes_globais || {};
  } else {
    const data = await api(`/api/colecoes/${colId}/itens`);
    state.itensColecaoAtual = data.itens;
    state.opcoesColecaoAtual = data.colecao.opcoes || {};
  }

  preencherDatalist('dl-idiomas', state.opcoesColecaoAtual.idiomas || []);
  preencherDatalist('dl-qualidades', state.opcoesColecaoAtual.qualidades || []);
  preencherDatalist('dl-raridades', state.opcoesColecaoAtual.raridades || []);
  carregarPastas();
  atualizarBadgesColecao();
  renderizarTabelaEstoque();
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
  document.getElementById('flt-sem-preco').checked = true;
  document.getElementById('flt-com-estoque').checked = true;
  renderizarTabelaEstoque();
}

function montarSelectCampo(itemId, campo, chaveOpcoes, valorAtual, larguraPx) {
  const lista = obterListaOpcoes(chaveOpcoes, valorAtual);
  const alvo = String(valorAtual || '').trim().toLowerCase();
  const optionsHtml = lista.map(op => {
    const sel = op.toLowerCase() === alvo ? 'selected' : '';
    return `<option value="${esc(op)}" ${sel}>${esc(op)}</option>`;
  }).join('');
  return `<select style="width:${larguraPx}px;" onchange="salvarCampo(${itemId}, {${campo}:this.value})">${optionsHtml}</select>`;
}

function montarSelectRaridade(item) {
  const daCarta = item.raridades_possiveis || [];
  const daColecao = state.opcoesColecaoAtual.raridades || [];
  const atual = item.raridade || '';

  if (!daCarta.length && !daColecao.length) {
    return `<input type="text" list="dl-raridades" value="${esc(atual)}" style="width:165px;" onchange="salvarCampo(${item.id}, {raridade:this.value})" />`;
  }

  let html = `<select style="width:170px;${daCarta.length > 1 ? 'border-color:#3b82f6;' : ''}" title="${daCarta.length > 1 ? 'Possíveis: ' + esc(daCarta.join(', ')) : ''}" onchange="salvarCampo(${item.id}, {raridade:this.value})">`;
  const jaListadas = new Set();

  if (atual && !daCarta.includes(atual) && !daColecao.includes(atual)) {
    html += `<option value="${esc(atual)}" selected>${esc(atual)}</option>`;
    jaListadas.add(atual);
  }
  if (daCarta.length) {
    html += `<optgroup label="Da carta (Yugipedia)">`;
    for (const r of daCarta) {
      jaListadas.add(r);
      html += `<option value="${esc(r)}" ${r === atual ? 'selected' : ''}>${esc(r)}</option>`;
    }
    html += `</optgroup>`;
  }
  const outras = daColecao.filter(r => !jaListadas.has(r));
  if (outras.length) {
    html += `<optgroup label="Outras da coleção">`;
    for (const r of outras) {
      html += `<option value="${esc(r)}" ${r === atual ? 'selected' : ''}>${esc(r)}</option>`;
    }
    html += `</optgroup>`;
  }
  html += `</select>`;
  return html;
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

function infoCodigoLocal(codigo) {
  const limpo = String(codigo || '').trim().replace(/^yugioh[_\-\s]*/i, '').toUpperCase();
  const m = limpo.match(/^([A-Z0-9]+)-(?:(EN|PT|DE|FR|IT|ES|JP|KR|AE|SP))?([A-Z]*\d+)(?:-?([A-Z]\d*|[A-Z]+))?$/);
  if (m) {
    return { baseSemRegiao: `${m[1]}-${m[3]}`, sufixo: m[4] || '' };
  }
  return { baseSemRegiao: limpo, sufixo: '' };
}

export function renderizarTabelaEstoque() {
  const wrap = document.getElementById('est-table-wrap');
  const scrollAntes = wrap ? wrap.scrollTop : 0;

  const q = document.getElementById('est-busca').value.trim().toLowerCase();
  const soEst = document.getElementById('flt-com-estoque').checked;
  const soSemP = document.getElementById('flt-sem-preco').checked;
  const soPend = document.getElementById('flt-pendentes').checked;
  const ocultarZeroMyp = document.getElementById('flt-ocultar-zero-myp')?.checked;

  const isGlobal = document.getElementById('est-colecao').value === '__ALL__';

  const basesComMercado = new Set();
  for (const x of state.itensColecaoAtual) {
    if ((x.qtd_mercado || 0) > 0) {
      const inf = infoCodigoLocal(x.codigo);
      if (!inf.sufixo) basesComMercado.add(`${x.colecao_id || ''}:${inf.baseSemRegiao}`);
    }
  }

  const filtrados = state.itensColecaoAtual.filter(i => {
    if (soEst && i.quantidade <= 0) return false;
    if (soSemP && !(i.quantidade > 0 && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0))) return false;
    if (soPend && !(i.sincronizado_myp === 0 && (i.quantidade > 0 || i.ja_no_myp === 1))) return false;
    if (ocultarZeroMyp && (i.qtd_mercado || 0) === 0 && (i.quantidade || 0) === 0 && !i.ja_no_myp) return false;
    if (q) {
      const hay = `${i.codigo} ${codigoCurto(i.codigo)} ${i.nome} ${i.observacao} ${i.raridade} ${i.idioma} ${i.colecao_nome || ''}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const { col, dir } = state.estoqueSort;
  if (col) {
    const mult = dir === 'asc' ? 1 : -1;
    filtrados.sort((a, b) => {
      if (col === 'codigo') return codigoCurto(a.codigo).localeCompare(codigoCurto(b.codigo), 'pt-BR', { numeric: true }) * mult;
      if (col === 'nome') return (a.nome || '').localeCompare(b.nome || '', 'pt-BR') * mult;
      return ((a[col] ?? -1) - (b[col] ?? -1)) * mult;
    });
  }
  document.querySelectorAll('#tab-estoque th[data-sort]').forEach(th => {
    const ind = th.querySelector('.sort-ind');
    if (ind) ind.textContent = th.dataset.sort === col ? (dir === 'asc' ? '▲' : '▼') : '';
  });

  const totalUnFiltradas = filtrados.reduce((s, x) => s + (x.quantidade > 0 ? x.quantidade : 0), 0);
  document.getElementById('est-resumo-filtro').textContent = `Exibindo ${filtrados.length} de ${state.itensColecaoAtual.length} linhas (${totalUnFiltradas} un. em estoque)`;

  document.getElementById('est-tbody').innerHTML = filtrados.map(i => {
    const temEst = i.quantidade > 0;
    const semPreco = temEst && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0);
    const pend = i.sincronizado_myp === 0 && (temEst || i.ja_no_myp === 1);
    const cls = [temEst ? 'com-estoque' : '', semPreco ? 'sem-preco' : '', pend ? 'pendente' : ''].join(' ').trim();
    const syncBadge = pend
      ? (i.quantidade === 0 ? '<span class="badge b-red">Zerar</span>' : '<span class="badge b-amber">Pend.</span>')
      : (i.ja_no_myp ? '<span class="badge b-green">OK</span>' : '<span class="muted">—</span>');

    const multiTag = (i.raridades_possiveis && i.raridades_possiveis.length > 1)
      ? ` <span class="badge b-blue" title="Raridades possíveis: ${esc(i.raridades_possiveis.join(', '))}">${i.raridades_possiveis.length} rars</span>`
      : '';
    const colTag = (isGlobal && i.colecao_nome)
      ? ` <span class="badge" style="background:#1e293b;color:#94a3b8;border:1px solid #334155;">${esc(i.colecao_nome)}</span>`
      : '';
    const infCod = infoCodigoLocal(i.codigo);
    const zeroOfertasTag = ((i.qtd_mercado || 0) === 0 && infCod.sufixo && basesComMercado.has(`${i.colecao_id || ''}:${infCod.baseSemRegiao}`))
      ? ` <span class="badge" style="background:#334155;color:#cbd5e1;font-size:10px;" title="0 ofertas no MYP; carta base possui ofertas">0 ofertas</span>`
      : '';

    const statusAtual = i.status || 'Vender';

    return `<tr class="${cls}" data-id="${i.id}">
      <td class="nowrap"><code title="${esc(i.codigo)}">${esc(codigoCurto(i.codigo))}</code></td>
      <td class="carta-col">${esc(i.nome)}${colTag}${multiTag}${zeroOfertasTag}</td>
      <td>${montarSelectCampo(i.id, 'idioma', 'idiomas', i.idioma || 'PT', 58)}</td>
      <td>${montarSelectCampo(i.id, 'qualidade', 'qualidades', i.qualidade || 'NM - Quase nova', 132)}</td>
      <td>${montarSelectRaridade(i)}</td>
      <td>${montarSelectCampo(i.id, 'status', 'status', statusAtual, 78)}</td>
      <td style="text-align:center;" class="nowrap">
        <div class="qty-box">
          <button type="button" class="qty-btn" onclick="alterarQtd(${i.id}, -1)">−</button>
          <input type="number" min="0" value="${i.quantidade}" class="qty-input ${temEst ? 'qty-pos' : 'qty-zero'}"
            onchange="salvarCampo(${i.id}, {quantidade:Math.max(0, parseInt(this.value||'0',10))})" />
          <button type="button" class="qty-btn" onclick="alterarQtd(${i.id}, 1)">+</button>
        </div>
        ${(i.qtd_reservada || 0) > 0 ? `<div style="margin-top:2px;"><span class="badge ${(i.qtd_disponivel_visual ?? 0) === 0 ? 'b-red' : 'b-amber'}" title="${i.qtd_reservada} un. em reserva(s) ativa(s)">Res: ${i.qtd_reservada}</span></div>` : ''}
      </td>
      <td class="num muted">${fmtBRL(i.min_preco_centavos)}</td>
      <td class="num muted">${fmtBRL(i.med_preco_centavos)}</td>
      <td class="num"><input type="text" class="est-preco-input" data-item-id="${i.id}" value="${fmtNumInput(i.preco_venda_centavos)}" placeholder="${semPreco ? 'DEFINIR!' : '—'}"
        style="width:74px;text-align:right;${semPreco ? 'border-color:#dc2626;color:#fca5a5;' : (temEst ? 'font-weight:700;' : '')}"
        onchange="salvarPreco(${i.id}, this.value)" onkeydown="aoPressionarTeclaPreco(event, ${i.id}, this)" /></td>
      <td><input type="text" list="dl-pastas" value="${esc(i.observacao)}" placeholder="Pasta / dano..." style="width:145px;" onchange="salvarCampo(${i.id}, {observacao:this.value})" /></td>
      <td>${syncBadge}</td>
      <td class="nowrap"><button class="btn btn-ghost btn-sm" title="Adicionar outra variante desta carta" onclick="abrirModalVar(${i.id})">+Var</button></td>
    </tr>`;
  }).join('');

  if (wrap) wrap.scrollTop = scrollAntes;
}

export async function alterarQtd(id, delta) {
  const item = state.itensColecaoAtual.find(x => x.id === id);
  if (!item) return;
  const qtdAtual = item.quantidade || 0;
  const novaQtd = Math.max(0, qtdAtual + delta);
  if (novaQtd === qtdAtual) return;
  if (delta > 0 && qtdAtual === 0 && (item.qtd_mercado || 0) === 0) {
    const info = infoCodigoLocal(item.codigo);
    if (info.sufixo) {
      const temBaseComMercado = state.itensColecaoAtual.some(x => {
        if (x.id === item.id || (x.qtd_mercado || 0) <= 0) return false;
        const infX = infoCodigoLocal(x.codigo);
        return !infX.sufixo && infX.baseSemRegiao === info.baseSemRegiao && (!x.colecao_id || !item.colecao_id || x.colecao_id === item.colecao_id);
      });
      if (temBaseComMercado && !confirm(`Atenção: '${codigoCurto(item.codigo)}' tem 0 ofertas no MYP; o mercado está concentrado na carta normal. Deseja adicionar estoque mesmo assim?`)) {
        return;
      }
    }
  }
  await salvarCampo(id, { quantidade: novaQtd });
}

export async function salvarCampo(id, payload) {
  const updated = await api(`/api/estoque/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const idx = state.itensColecaoAtual.findIndex(x => x.id === id);
  if (idx >= 0) Object.assign(state.itensColecaoAtual[idx], updated);
  atualizarBadgesColecao();
  renderizarTabelaEstoque();
  atualizarBadgesGlobais();
  if ('observacao' in payload) carregarPastas();
  toast('Salvo');
}

export async function aoPressionarTeclaPreco(ev, id, el) {
  if (ev.key !== 'Enter') return;
  ev.preventDefault();
  const inputs = [...document.querySelectorAll('#est-tbody input.est-preco-input')];
  const idx = inputs.indexOf(el);
  const nextId = idx >= 0 && idx + 1 < inputs.length ? inputs[idx + 1].dataset.itemId : null;
  await salvarPreco(id, el.value);
  if (nextId) {
    const nextEl = document.querySelector(`#est-tbody input.est-preco-input[data-item-id="${nextId}"]`);
    if (nextEl) { nextEl.focus(); nextEl.select(); }
  }
}

export async function salvarPreco(id, valStr) {
  const limpo = valStr.trim();
  await salvarCampo(id, limpo === '' ? { limpar_preco: true } : { preco_venda_centavos: parseBRL(limpo) });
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
    toast(`Precificadas: ${r.atualizados}. Sem referência no MYP: ${r.sem_referencia}.`);
    await carregarItensColecao();
    atualizarBadgesGlobais();
  });
}

export function exportarMYP(modo) {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || colId === '__ALL__') return;
  const semPreco = state.itensColecaoAtual.filter(i => i.quantidade > 0 && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0)).length;
  if (semPreco > 0 && !confirm(`Existem ${semPreco} carta(s) com estoque e SEM PREÇO definido. Elas serão ignoradas no CSV. Continuar?`)) return;
  window.location.href = `/api/colecoes/${colId}/exportar-myp?modo=${modo}`;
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
  document.getElementById('mv-cat-id').value = item.catalogo_id;
  document.getElementById('mv-titulo').textContent = `${codigoCurto(item.codigo)} — ${item.nome}`;
  preencherSelectModal('mv-idioma', 'idiomas', item.idioma || 'PT');
  preencherSelectModal('mv-qualidade', 'qualidades', item.qualidade || 'NM - Quase nova');
  preencherSelectModal('mv-status', 'status', item.status || 'Vender');
  document.getElementById('mv-qtd').value = '1';
  document.getElementById('mv-preco').value = '';
  document.getElementById('mv-obs').value = '';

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
}

export async function confirmarNovaVariante() {
  const precoStr = document.getElementById('mv-preco').value.trim();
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
      preco_venda_centavos: precoStr ? parseBRL(precoStr) : null,
      observacao: document.getElementById('mv-obs').value.trim(),
    }),
  });
  fecharModalVar();
  toast('Variante adicionada.');
  await carregarItensColecao();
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
