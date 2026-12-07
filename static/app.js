let colecoesCache = [];
let itensColecaoAtual = [];
let opcoesColecaoAtual = {};
let diffAtual = null;
let yugiPreviewAtual = null;
let yugiMapaCustom = {}; // { "Grand Master Rare": "Starlight Rare" | "__IGNORAR__" | "__MANTER__" }
let carrinhoVenda = [];
let clientesCache = [];
let vendasCache = [];
let resultadosBuscaVenda = [];
let selecionarClienteAposSalvar = false;

const OPCOES_PADRAO = {
  idiomas: ['PT', 'EN', 'ES', 'FR', 'GR', 'IT', 'JP', 'KO', 'RS', 'CH', 'TH'],
  qualidades: [
    'NM - Quase nova',
    'SP - Pouco jogada',
    'MP - Muito jogada',
    'HP - Jogada demais',
    'DM - Danificada'
  ],
  status: ['Vender', 'Exibir']
};

const hoje = new Date().toISOString().slice(0, 10);
['v-data', 'cp-data', 'dp-data'].forEach(id => {
  const el = document.getElementById(id);
  if (el) el.value = hoje;
});

function esc(s) {
  return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function codigoCurto(cod) {
  return String(cod || '').replace(/^yugioh[_\-\s]*/i, '').toUpperCase();
}
function fmtBRL(c) {
  if (c === null || c === undefined) return '—';
  return (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}
function fmtNumInput(c) {
  if (c === null || c === undefined) return '';
  return (c / 100).toFixed(2).replace('.', ',');
}
function parseBRL(str) {
  if (!str) return 0;
  let s = String(str).replace(/[R$\s]/gi, '');
  if (s.includes(',') && s.includes('.')) s = s.replace(/\./g, '').replace(',', '.');
  else if (s.includes(',')) s = s.replace(',', '.');
  const n = Number(s);
  return Number.isFinite(n) ? Math.round(n * 100) : 0;
}
function toast(msg, erro = false) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.background = erro ? '#7f1d1d' : '#064e3b';
  el.style.borderColor = erro ? '#dc2626' : '#059669';
  el.style.display = 'block';
  clearTimeout(el._t);
  el._t = setTimeout(() => { el.style.display = 'none'; }, 3800);
}
async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  if (!res.ok) {
    let msg = `Erro HTTP ${res.status}`;
    try { const j = await res.json(); msg = j.detail || msg; } catch {}
    toast(msg, true);
    throw new Error(msg);
  }
  return res.json();
}
function abrirTab(nome, btn) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById('tab-' + nome).classList.add('active');
  document.querySelectorAll('.nav button').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (nome === 'dashboard') carregarDashboard();
  if (nome === 'estoque') carregarColecoes().then(carregarItensColecao);
  if (nome === 'importar') carregarColecoes();
  if (nome === 'importar') { carregarColecoes(); carregarSyncLogs(); }
  if (nome === 'vendas') { carregarClientes().then(() => { carregarVendas(); }); }
  if (nome === 'financeiro') { carregarColecoes(); carregarCompras(); carregarDespesas(); }
}

// ---------- DASHBOARD ----------
async function carregarDashboard() {
  const mes = document.getElementById('dash-mes').value;
  const d = await api('/api/dashboard' + (mes ? `?mes=${mes}` : ''));
  const badgeGlobal = document.getElementById('alerta-global-sem-preco');
  if (d.estoque.sem_preco > 0) {
    badgeGlobal.textContent = `${d.estoque.sem_preco} carta(s) com estoque SEM PREÇO`;
    badgeGlobal.style.display = 'inline-block';
  } else {
    badgeGlobal.style.display = 'none';
  }

  const saldoFreteCls = d.vendas.saldo_fretes >= 0 ? 'text-green' : 'text-red';
  const fluxoCls = d.fluxo_caixa >= 0 ? 'text-green' : 'text-red';
  document.getElementById('dash-kpis').innerHTML = `
    <div class="kpi"><div class="lbl">Faturamento Bruto (CNPJ)</div><div class="val">${fmtBRL(d.vendas.bruto_total)}</div>
      <div class="sub">MYP: ${fmtBRL(d.vendas.bruto_myp)} | Presencial: ${fmtBRL(d.vendas.bruto_presencial)}</div></div>
    <div class="kpi"><div class="lbl">Receita Líquida Vendas</div><div class="val text-green">${fmtBRL(d.vendas.liquido_vendas)}</div>
      <div class="sub">Taxas MYP: ${fmtBRL(d.vendas.total_taxas)} | ${d.vendas.qtd_vendas} venda(s)${d.vendas.a_receber > 0 ? ` | <span class="text-amber">A receber: ${fmtBRL(d.vendas.a_receber)}</span>` : ''}</div></div>
    <div class="kpi"><div class="lbl">Saldo de Fretes</div><div class="val ${saldoFreteCls}">${fmtBRL(d.vendas.saldo_fretes)}</div>
      <div class="sub">Recebido menos frete real + embalagem</div></div>
    <div class="kpi"><div class="lbl">Compras (Selados/Lotes)</div><div class="val text-amber">${fmtBRL(d.total_compras)}</div>
      <div class="sub">Despesas operacionais: ${fmtBRL(d.total_despesas)}</div></div>
    <div class="kpi"><div class="lbl">Fluxo de Caixa Real</div><div class="val ${fluxoCls}">${fmtBRL(d.fluxo_caixa)}</div>
      <div class="sub">Líquido - Compras - Despesas</div></div>
    <div class="kpi"><div class="lbl">Estoque Atual (${d.estoque.unidades} un.)</div><div class="val">${fmtBRL(d.estoque.valor_seu_preco)}</div>
      <div class="sub">Base Mín. MYP: ${fmtBRL(d.estoque.valor_min_myp)}</div></div>
  `;

  document.getElementById('dash-roi-body').innerHTML = d.roi_colecoes.map(r => {
    const rec = r.investido > 0 ? ((r.vendido_bruto / r.investido) * 100).toFixed(1) + '%' : '—';
    return `<tr>
      <td>${esc(r.nome_exibicao)}</td>
      <td class="num">${fmtBRL(r.investido)}</td>
      <td class="num">${fmtBRL(r.vendido_bruto)}</td>
      <td class="num">${rec}</td>
      <td class="num">${r.unidades_restantes}</td>
      <td class="num">${fmtBRL(r.valor_restante)}</td>
    </tr>`;
  }).join('') || '<tr><td colspan="6" class="muted">Nenhuma coleção cadastrada ainda. Importe um CSV na aba Importar MYP.</td></tr>';
}

function irParaSemPreco() {
  document.getElementById('flt-sem-preco').checked = true;
  document.getElementById('flt-com-estoque').checked = true;
  abrirTab('estoque', document.querySelectorAll('.nav button')[1]);
}

// ---------- ESTOQUE ----------
async function carregarColecoes() {
  colecoesCache = await api('/api/colecoes');
  const sel = document.getElementById('est-colecao');
  const atual = sel.value;
  sel.innerHTML = colecoesCache.map(c =>
    `<option value="${c.id}">${esc(c.nome_exibicao)} (${c.total_unidades} un.${c.sem_preco ? ` | ${c.sem_preco} s/ preço` : ''})</option>`
  ).join('') || '<option value="">Nenhuma coleção importada</option>';
  if (atual && colecoesCache.some(c => String(c.id) === atual)) sel.value = atual;

  const optsColecoes = colecoesCache.map(c => `<option value="${c.id}">${esc(c.nome_exibicao)}</option>`).join('');
  const cpCol = document.getElementById('cp-colecao');
  if (cpCol) cpCol.innerHTML = '<option value="">Sem vínculo de coleção</option>' + optsColecoes;

  const impCol = document.getElementById('imp-colecao-id');
  if (impCol) {
    const impAtual = impCol.value;
    impCol.innerHTML = '<option value="">Detectar pelo nome do arquivo (MYP)</option>' + optsColecoes;
    if (impAtual && colecoesCache.some(c => String(c.id) === impAtual)) impCol.value = impAtual;
  }
}

async function carregarItensColecao() {
  const colId = document.getElementById('est-colecao').value;
  if (!colId) { document.getElementById('est-tbody').innerHTML = ''; return; }
  const data = await api(`/api/colecoes/${colId}/itens`);
  itensColecaoAtual = data.itens;
  opcoesColecaoAtual = data.colecao.opcoes || {};
  preencherDatalist('dl-idiomas', opcoesColecaoAtual.idiomas || []);
  preencherDatalist('dl-qualidades', opcoesColecaoAtual.qualidades || []);
  preencherDatalist('dl-raridades', opcoesColecaoAtual.raridades || []);
  atualizarBadgesColecao();
  renderizarTabelaEstoque();
}

function preencherDatalist(id, arr) {
  document.getElementById(id).innerHTML = arr.map(v => `<option value="${esc(v)}"></option>`).join('');
}

function atualizarBadgesColecao() {
  const totalUn = itensColecaoAtual.reduce((s, i) => s + (i.quantidade > 0 ? i.quantidade : 0), 0);
  const semPreco = itensColecaoAtual.filter(i => i.quantidade > 0 && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0)).length;
  const pend = itensColecaoAtual.filter(i => i.sincronizado_myp === 0 && (i.quantidade > 0 || i.ja_no_myp === 1)).length;
  const bSp = document.getElementById('est-badge-sem-preco');
  const bPd = document.getElementById('est-badge-pendentes');
  bSp.style.display = semPreco > 0 ? 'inline-block' : 'none';
  bSp.textContent = `${semPreco} sem preço`;
  bPd.style.display = pend > 0 ? 'inline-block' : 'none';
  bPd.textContent = `${pend} pendente(s) MYP`;

  const sel = document.getElementById('est-colecao');
  const opt = sel && sel.options[sel.selectedIndex];
  const colObj = colecoesCache.find(c => String(c.id) === sel.value);
  if (opt && colObj) {
    colObj.total_unidades = totalUn;
    colObj.sem_preco = semPreco;
    opt.textContent = `${colObj.nome_exibicao} (${totalUn} un.${semPreco ? ` | ${semPreco} s/ preço` : ''})`;
  }
}

function filtrarSemPrecoColecao() {
  document.getElementById('flt-sem-preco').checked = true;
  document.getElementById('flt-com-estoque').checked = true;
  renderizarTabelaEstoque();
}

function obterListaOpcoes(chave, valorAtual = '') {
  const padrao = OPCOES_PADRAO[chave] || [];
  const doMyp = opcoesColecaoAtual[chave] || [];
  const mapaMyp = new Map(doMyp.map(v => [v.toLowerCase(), v]));
  const resultado = [];
  const vistos = new Set();

  const adicionar = (val) => {
    const limpo = String(val || '').trim();
    if (!limpo) return;
    const key = limpo.toLowerCase();
    if (vistos.has(key)) return;
    vistos.add(key);
    // Usa a grafia exata do MYP se existir em _opcoes_
    resultado.push(mapaMyp.get(key) || limpo);
  };

  padrao.forEach(adicionar);
  doMyp.forEach(adicionar);
  if (valorAtual) adicionar(valorAtual);
  return resultado;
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
  const daColecao = opcoesColecaoAtual.raridades || [];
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

function renderizarTabelaEstoque() {
  const wrap = document.getElementById('est-table-wrap');
  const scrollAntes = wrap ? wrap.scrollTop : 0;

  const q = document.getElementById('est-busca').value.trim().toLowerCase();
  const soEst = document.getElementById('flt-com-estoque').checked;
  const soSemP = document.getElementById('flt-sem-preco').checked;
  const soPend = document.getElementById('flt-pendentes').checked;

  const filtrados = itensColecaoAtual.filter(i => {
    if (soEst && i.quantidade <= 0) return false;
    if (soSemP && !(i.quantidade > 0 && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0))) return false;
    if (soPend && !(i.sincronizado_myp === 0 && (i.quantidade > 0 || i.ja_no_myp === 1))) return false;
    if (q) {
      const hay = `${i.codigo} ${codigoCurto(i.codigo)} ${i.nome} ${i.observacao} ${i.raridade} ${i.idioma}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const totalUnFiltradas = filtrados.reduce((s, x) => s + (x.quantidade > 0 ? x.quantidade : 0), 0);
  document.getElementById('est-resumo-filtro').textContent = `Exibindo ${filtrados.length} de ${itensColecaoAtual.length} linhas (${totalUnFiltradas} un. em estoque)`;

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

    const statusAtual = i.status || 'Vender';

    return `<tr class="${cls}" data-id="${i.id}">
      <td class="nowrap"><code title="${esc(i.codigo)}">${esc(codigoCurto(i.codigo))}</code></td>
      <td class="carta-col">${esc(i.nome)}${multiTag}</td>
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
      </td>
      <td class="num muted">${fmtBRL(i.min_preco_centavos)}</td>
      <td class="num muted">${fmtBRL(i.med_preco_centavos)}</td>
      <td class="num"><input type="text" value="${fmtNumInput(i.preco_venda_centavos)}" placeholder="${semPreco ? 'DEFINIR!' : '—'}"
        style="width:74px;text-align:right;${semPreco ? 'border-color:#dc2626;color:#fca5a5;' : (temEst ? 'font-weight:700;' : '')}"
        onchange="salvarPreco(${i.id}, this.value)" /></td>
      <td><input type="text" value="${esc(i.observacao)}" placeholder="Pasta / dano..." style="width:145px;" onchange="salvarCampo(${i.id}, {observacao:this.value})" /></td>
      <td>${syncBadge}</td>
      <td class="nowrap"><button class="btn btn-ghost btn-sm" title="Adicionar outra variante desta carta" onclick="abrirModalVar(${i.id})">+Var</button></td>
    </tr>`;
  }).join('');

  if (wrap) wrap.scrollTop = scrollAntes;
}

async function alterarQtd(id, delta) {
  const item = itensColecaoAtual.find(x => x.id === id);
  if (!item) return;
  const novaQtd = Math.max(0, (item.quantidade || 0) + delta);
  if (novaQtd === item.quantidade) return;
  await salvarCampo(id, { quantidade: novaQtd });
}

async function salvarCampo(id, payload) {
  const updated = await api(`/api/estoque/${id}`, {
    method: 'PATCH', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
  });
  const idx = itensColecaoAtual.findIndex(x => x.id === id);
  if (idx >= 0) Object.assign(itensColecaoAtual[idx], updated);
  atualizarBadgesColecao();
  renderizarTabelaEstoque();
  toast('Salvo');
}

async function salvarPreco(id, valStr) {
  const limpo = valStr.trim();
  await salvarCampo(id, limpo === '' ? { limpar_preco: true } : { preco_venda_centavos: parseBRL(limpo) });
}

async function aplicarPrecificacaoLote() {
  const colId = document.getElementById('est-colecao').value;
  if (!colId) return;
  const body = {
    base: document.getElementById('prec-base').value,
    percentual: parseFloat(document.getElementById('prec-pct').value || '0'),
    piso_centavos: parseBRL(document.getElementById('prec-piso').value),
    arredondamento_centavos: parseInt(document.getElementById('prec-arred').value, 10),
    escopo: document.getElementById('prec-escopo').value
  };
  const r = await api(`/api/colecoes/${colId}/precificar-lote`, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
  });
  toast(`Precificadas: ${r.atualizados}. Sem referência no MYP: ${r.sem_referencia}.`);
  await carregarItensColecao();
}

function exportarMYP(modo) {
  const colId = document.getElementById('est-colecao').value;
  if (!colId) return;
  const semPreco = itensColecaoAtual.filter(i => i.quantidade > 0 && (!i.preco_venda_centavos || i.preco_venda_centavos <= 0)).length;
  if (semPreco > 0 && !confirm(`Existem ${semPreco} carta(s) com estoque e SEM PREÇO definido. Elas serão ignoradas no CSV. Continuar?`)) return;
  window.location.href = `/api/colecoes/${colId}/exportar-myp?modo=${modo}`;
}

async function marcarSincronizado() {
  const colId = document.getElementById('est-colecao').value;
  if (!colId || !confirm('Confirmar que o último CSV já foi enviado com sucesso no MYP?')) return;
  await api(`/api/colecoes/${colId}/marcar-sincronizado`, { method: 'POST' });
  toast('Coleção marcada como sincronizada.');
  await carregarItensColecao();
}

function preencherSelectModal(elId, chaveOpcoes, valorSelecionado) {
  const el = document.getElementById(elId);
  const lista = obterListaOpcoes(chaveOpcoes, valorSelecionado);
  const alvo = String(valorSelecionado || '').trim().toLowerCase();
  el.innerHTML = lista.map(op =>
    `<option value="${esc(op)}" ${op.toLowerCase() === alvo ? 'selected' : ''}>${esc(op)}</option>`
  ).join('');
}

function abrirModalVar(itemId) {
  const item = itensColecaoAtual.find(x => x.id === itemId);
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
  const daColecao = opcoesColecaoAtual.raridades || [];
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

async function confirmarNovaVariante() {
  const precoStr = document.getElementById('mv-preco').value.trim();
  await api('/api/estoque', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      catalogo_id: parseInt(document.getElementById('mv-cat-id').value, 10),
      idioma: document.getElementById('mv-idioma').value,
      qualidade: document.getElementById('mv-qualidade').value,
      raridade: document.getElementById('mv-raridade-sel').value,
      status: document.getElementById('mv-status').value,
      quantidade: parseInt(document.getElementById('mv-qtd').value || '0', 10),
      preco_venda_centavos: precoStr ? parseBRL(precoStr) : null,
      observacao: document.getElementById('mv-obs').value.trim()
    })
  });
  fecharModalVar();
  toast('Variante adicionada.');
  await carregarItensColecao();
}
function fecharModalVar() { document.getElementById('modal-var').style.display = 'none'; }

// ---------- IMPORTAR MYP & RECONCILIAÇÃO YUGIPEDIA ----------
async function enviarCSV() {
  const fileEl = document.getElementById('imp-file');
  if (!fileEl.files.length) return toast('Selecione um arquivo CSV.', true);
  const fd = new FormData();
  fd.append('file', fileEl.files[0]);
  fd.append('colecao_id_manual', document.getElementById('imp-colecao-id').value);
  fd.append('colecao_slug_manual', document.getElementById('imp-slug').value.trim());

  const res = await api('/api/importar/csv', { method: 'POST', body: fd });
  fileEl.value = '';

  document.getElementById('imp-yugi-card').style.display = 'none';
  document.getElementById('imp-diff-card').style.display = 'none';

  if (res.tipo === 'YUGIPEDIA_PREVIEW') {
    abrirPreviewYugipedia(res);
  } else if (res.tipo === 'ESTOQUE_DIFF') {
    diffAtual = res;
    document.getElementById('imp-feedback').innerHTML = `<span class="badge b-blue">Análise concluída para ${esc(res.colecao_slug)}: ${res.diffs.length} registros comparados.</span>`;
    document.getElementById('imp-diff-card').style.display = 'block';
    document.getElementById('imp-diff-body').innerHTML = res.diffs.map((d, idx) => {
      const checked = (d.status_diff === 'NOVO_NO_MYP' || d.status_diff === 'DIVERGENTE' || d.status_diff === 'IGUAL') ? 'checked' : '';
      const badgeCls = d.status_diff === 'IGUAL' ? 'b-green' : (d.status_diff === 'SOMENTE_LOCAL' ? 'b-red' : 'b-amber');
      const acaoLbl = { criar: 'Criar local', atualizar_local: 'Sobrescrever local c/ MYP', vincular_id: 'Vincular ID MYP', zerar_local: 'Zerar local (esgotou no MYP)' }[d.acao_sugerida];
      return `<tr>
        <td><input type="checkbox" class="chk-diff" data-idx="${idx}" ${checked} /></td>
        <td><span class="badge ${badgeCls}">${d.status_diff}</span></td>
        <td><code>${esc(codigoCurto(d.codigo))}</code></td>
        <td>${esc(d.nome)} <span class="muted">(${esc([d.idioma, d.qualidade, d.raridade].filter(Boolean).join(' / '))})</span></td>
        <td class="num">${d.qtd_local}x / ${fmtBRL(d.preco_local)}</td>
        <td class="num">${d.qtd_myp}x / ${fmtBRL(d.preco_myp)}</td>
        <td>${acaoLbl}</td>
      </tr>`;
    }).join('');
  } else if (res.tipo === 'SYNC_LOG') {
    const cor = (res.total_falhas > 0 || res.total_pendentes > 0) ? 'b-amber' : 'b-green';
    document.getElementById('imp-feedback').innerHTML = `<span class="badge ${cor}">${esc(res.mensagem)}</span>`;
    toast(res.mensagem);
    await carregarColecoes();
    await carregarSyncLogs();
  } else {
    document.getElementById('imp-feedback').innerHTML = `<span class="badge b-green">${esc(res.mensagem)}</span>`;
    toast(res.mensagem);
    await carregarColecoes();
  }
}

function abrirPreviewYugipedia(res) {
  yugiPreviewAtual = res;
  yugiMapaCustom = {};
  (res.raridades_nao_mapeadas || []).forEach(r => { yugiMapaCustom[r] = '__MANTER__'; });

  res.itens.forEach(it => {
    it._aplicar = Boolean(it.aplicar_sugerido);
    it._atualizar_estoque = Boolean(it.atualizar_estoque_sugerido);
    it._raridades_finais = [...(it.raridades_mapeadas || [])];
    it._raridade_padrao = it.raridade_padrao || '';
  });

  document.getElementById('imp-feedback').innerHTML =
    `<span class="badge b-blue">Análise Yugipedia pronta para '${esc(res.colecao_slug)}'. Confira abaixo antes de aplicar.</span>`;

  document.getElementById('yugi-badges').innerHTML = `
    <span class="badge b-green">${res.resumo.ok} OK</span>
    <span class="badge b-amber">${res.resumo.atencao} Atenção</span>
    <span class="badge b-red">${res.resumo.sem_match} Sem Match</span>
    ${res.resumo.yugipedia_sobrando ? `<span class="badge b-blue">${res.resumo.yugipedia_sobrando} extra(s) no Yugipedia</span>` : ''}
  `;

  document.getElementById('yugi-so-problemas').checked = (res.resumo.atencao > 0 || res.resumo.sem_match > 0);
  renderizarMapaNaoMapeadas();
  renderizarPreviewYugipedia();
  document.getElementById('imp-yugi-card').style.display = 'block';
}

function renderizarMapaNaoMapeadas() {
  const box = document.getElementById('yugi-nao-mapeadas-box');
  const naoMap = yugiPreviewAtual?.raridades_nao_mapeadas || [];
  const opMyp = yugiPreviewAtual?.opcoes_raridades_myp || [];

  if (!naoMap.length) {
    box.style.display = 'none';
    return;
  }

  const avisoOp = opMyp.length
    ? 'Defina abaixo para qual raridade do MYP cada termo novo deve ser mapeado (ou ignore):'
    : 'Você ainda não importou o arquivo _opcoes_ desta coleção do MYP. Recomenda-se importar _opcoes_ primeiro para traduzir raridades automaticamente.';

  box.style.display = 'block';
  box.innerHTML = `
    <div style="font-weight:700;margin-bottom:6px;">Raridades do Yugipedia não encontradas no dropdown do MYP (${naoMap.length})</div>
    <div class="muted" style="margin-bottom:8px;">${avisoOp}</div>
    <div class="row">
      ${naoMap.map(r => {
        const atual = yugiMapaCustom[r] || '__MANTER__';
        return `<div style="background:#0f172a;border:1px solid var(--border);border-radius:6px;padding:6px 8px;display:flex;align-items:center;gap:6px;">
          <strong>${esc(r)}</strong> &rarr;
          <select onchange="definirMapaRaridade('${esc(r).replace(/'/g, "\\'")}', this.value)">
            <option value="__MANTER__" ${atual === '__MANTER__' ? 'selected' : ''}>Manter "${esc(r)}"</option>
            <option value="__IGNORAR__" ${atual === '__IGNORAR__' ? 'selected' : ''}>Ignorar esta raridade</option>
            ${opMyp.map(op => `<option value="${esc(op)}" ${atual === op ? 'selected' : ''}>${esc(op)}</option>`).join('')}
          </select>
        </div>`;
      }).join('')}
    </div>
  `;
}

function recalcularRaridadesItemYugi(it) {
  const opMyp = yugiPreviewAtual.opcoes_raridades_myp || [];
  const origs = it.raridades_originais || [];
  const mapAuto = it.raridades_mapeadas || [];
  const novas = [];

  origs.forEach((orig, idx) => {
    const custom = yugiMapaCustom[orig];
    let finalVal;
    if (custom === '__IGNORAR__') {
      return;
    } else if (custom && custom !== '__MANTER__') {
      finalVal = custom;
    } else {
      finalVal = mapAuto[idx] || orig;
    }
    if (finalVal && !novas.includes(finalVal)) novas.push(finalVal);
  });

  it._raridades_finais = novas;
  if (!novas.includes(it._raridade_padrao)) {
    it._raridade_padrao = novas[0] || (opMyp[0] || it.raridade_atual || '');
  }
}

function definirMapaRaridade(orig, destino) {
  yugiMapaCustom[orig] = destino;
  yugiPreviewAtual.itens.forEach(it => recalcularRaridadesItemYugi(it));
  renderizarPreviewYugipedia();
}

function trocarMatchYugipedia(itemIdx, yugiIdxStr) {
  const it = yugiPreviewAtual.itens[itemIdx];
  if (yugiIdxStr === '') {
    it.yugipedia_idx = null;
    it.yugipedia_codigo = '';
    it.yugipedia_nome = '';
    it.raridades_originais = [];
    it.raridades_mapeadas = [];
    it._raridades_finais = [];
    it._raridade_padrao = it.raridade_atual || '';
    it.status = 'SEM_MATCH';
    it.motivo = 'Sem vínculo';
    it._aplicar = false;
  } else {
    const ye = yugiPreviewAtual.yugipedia_entradas.find(e => String(e.idx) === yugiIdxStr);
    if (ye) {
      it.yugipedia_idx = ye.idx;
      it.yugipedia_codigo = ye.codigo;
      it.yugipedia_nome = ye.nome;
      it.raridades_originais = [...ye.raridades_originais];
      it.raridades_mapeadas = [...ye.raridades_mapeadas];
      recalcularRaridadesItemYugi(it);
      it.status = 'OK';
      it.motivo = 'Vinculado manualmente';
      it._aplicar = true;
      it._atualizar_estoque = !it.ja_no_myp;
    }
  }
  renderizarPreviewYugipedia();
}

function trocarRaridadePadraoYugi(itemIdx, val) {
  const it = yugiPreviewAtual.itens[itemIdx];
  it._raridade_padrao = val;
  if (val && !it._raridades_finais.includes(val)) {
    it._raridades_finais.unshift(val);
  }
}

function alternarAplicarYugi(itemIdx, checked) {
  yugiPreviewAtual.itens[itemIdx]._aplicar = checked;
}

function marcarTodosYugi(marcar) {
  if (!yugiPreviewAtual) return;
  yugiPreviewAtual.itens.forEach(it => {
    it._aplicar = marcar ? (it._raridades_finais.length > 0 || Boolean(it._raridade_padrao)) : false;
  });
  renderizarPreviewYugipedia();
}

function renderizarPreviewYugipedia() {
  if (!yugiPreviewAtual) return;
  const soProb = document.getElementById('yugi-so-problemas').checked;
  const opMyp = yugiPreviewAtual.opcoes_raridades_myp || [];
  const entradas = yugiPreviewAtual.yugipedia_entradas || [];

  const rows = [];
  yugiPreviewAtual.itens.forEach((it, idx) => {
    if (soProb && it.status === 'OK') return;

    const badgeCls = it.status === 'OK' ? 'b-green' : (it.status === 'ATENCAO' ? 'b-amber' : 'b-red');
    const rarsFinais = it._raridades_finais || [];

    // Monta seletor de correspondência do Yugipedia (prioriza entradas do mesmo código base)
    const baseMyp = codigoCurto(it.codigo_myp).replace(/[A-Z]\d*$/, '');
    const relacionadas = entradas.filter(e => codigoCurto(e.codigo).startsWith(baseMyp.slice(0, -1)) || e.idx === it.yugipedia_idx);
    const listaDropdown = relacionadas.length ? relacionadas : entradas.slice(0, 60);

    let selYugi = `<select style="max-width:290px;" onchange="trocarMatchYugipedia(${idx}, this.value)">`;
    selYugi += `<option value="">-- Sem vínculo --</option>`;
    listaDropdown.forEach(e => {
      selYugi += `<option value="${e.idx}" ${e.idx === it.yugipedia_idx ? 'selected' : ''}>${esc(e.codigo)} — ${esc(e.nome)}</option>`;
    });
    if (relacionadas.length < entradas.length) {
      selYugi += `<optgroup label="Todas do CSV">`;
      entradas.forEach(e => {
        if (!relacionadas.includes(e)) {
          selYugi += `<option value="${e.idx}">${esc(e.codigo)} — ${esc(e.nome)}</option>`;
        }
      });
      selYugi += `</optgroup>`;
    }
    selYugi += `</select>`;

    // Monta seletor de raridade padrão
    const opcoesPadrao = [...new Set([...rarsFinais, ...opMyp, it._raridade_padrao].filter(Boolean))];
    const selPadrao = `<select style="width:165px;" onchange="trocarRaridadePadraoYugi(${idx}, this.value)">
      ${opcoesPadrao.map(op => `<option value="${esc(op)}" ${op === it._raridade_padrao ? 'selected' : ''}>${esc(op)}</option>`).join('')}
    </select>`;

    const chipsRars = rarsFinais.length
      ? rarsFinais.map(r => `<span class="badge ${opMyp.length && !opMyp.includes(r) ? 'b-amber' : 'b-blue'}" style="margin:1px;">${esc(r)}</span>`).join(' ')
      : '<span class="muted">—</span>';

    rows.push(`<tr>
      <td><input type="checkbox" ${it._aplicar ? 'checked' : ''} onchange="alternarAplicarYugi(${idx}, this.checked)" /></td>
      <td>
        <span class="badge ${badgeCls}">${it.status}</span>
        ${it.ja_no_myp ? '<div class="muted" style="font-size:10px;margin-top:2px;">Já no MYP (só atualiza opções)</div>' : ''}
        <div class="muted" style="font-size:10px;margin-top:2px;">${esc(it.motivo)}</div>
      </td>
      <td class="carta-col">
        <code>${esc(codigoCurto(it.codigo_myp))}</code><br/>
        <span>${esc(it.nome_myp)}</span>
        <div class="muted" style="font-size:11px;">Atual: ${esc(it.raridade_atual || '—')}</div>
      </td>
      <td>${selYugi}</td>
      <td>${chipsRars}</td>
      <td>${selPadrao}</td>
    </tr>`);
  });

  document.getElementById('imp-yugi-body').innerHTML = rows.join('') ||
    '<tr><td colspan="6" class="muted">Nenhum item com Atenção ou Sem Match. Desmarque o filtro acima para ver todas as cartas OK e clique em "Confirmar e Aplicar no Banco".</td></tr>';
}

async function aplicarYugipediaConfirmado() {
  if (!yugiPreviewAtual) return;
  const selecionados = yugiPreviewAtual.itens
    .filter(it => it._aplicar && (it._raridades_finais.length > 0 || it._raridade_padrao))
    .map(it => ({
      catalogo_id: it.catalogo_id,
      raridade_padrao: it._raridade_padrao,
      raridades_possiveis: it._raridades_finais,
      atualizar_linhas_estoque: !it.ja_no_myp
    }));

  if (!selecionados.length) return toast('Nenhuma carta marcada para aplicar.', true);

  const res = await api('/api/importar/yugipedia/aplicar', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ colecao_id: yugiPreviewAtual.colecao_id, itens: selecionados })
  });

  toast(`Reconciliação aplicada: ${res.aplicados} carta(s) no catálogo, ${res.linhas_atualizadas} linha(s) de estoque corrigidas.`);
  document.getElementById('imp-yugi-card').style.display = 'none';
  yugiPreviewAtual = null;
  await carregarColecoes();
}

// ---------- CONCILIAÇÃO ESTOQUE MYP ----------
function marcarDiffs(soDivergentes) {
  document.querySelectorAll('.chk-diff').forEach(chk => {
    const d = diffAtual.diffs[parseInt(chk.dataset.idx, 10)];
    chk.checked = soDivergentes ? (d.status_diff !== 'SOMENTE_LOCAL') : false;
  });
}

async function aplicarConciliacao() {
  const selecionados = [];
  document.querySelectorAll('.chk-diff:checked').forEach(chk => {
    const d = diffAtual.diffs[parseInt(chk.dataset.idx, 10)];
    selecionados.push({
      acao: d.acao_sugerida,
      estoque_item_id: d.estoque_item_id,
      idestoque_myp: d.idestoque_myp || '',
      idproduto: d.idproduto || '',
      codigo: d.codigo || '',
      nome: d.nome || '',
      idioma: d.idioma || '',
      qualidade: d.qualidade || '',
      raridade: d.raridade || '',
      status: d.status || '',
      quantidade: d.qtd_myp,
      preco_centavos: d.preco_myp,
      min_preco_centavos: d.min_preco_centavos,
      med_preco_centavos: d.med_preco_centavos
    });
  });
  if (!selecionados.length) return toast('Nenhum item marcado.', true);
  const res = await api('/api/importar/estoque/aplicar', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ colecao_id: diffAtual.colecao_id, itens: selecionados })
  });
  toast(`${res.aplicados} registro(s) conciliados com sucesso.`);
  document.getElementById('imp-diff-card').style.display = 'none';
  await carregarColecoes();
}

// ---------- VENDAS & CLIENTES ----------
const FORMA_PGTO_LABEL = {
  PIX: 'PIX', DINHEIRO: 'Dinheiro', CARTAO: 'Cartão', SALDO_MYP: 'Saldo MYP', CONTA_TROCA: 'Conta / Troca'
};

function abrirSubTabVenda(nome, btn) {
  document.querySelectorAll('#tab-vendas .subtab').forEach(el => el.classList.remove('active'));
  document.getElementById('vsub-' + nome).classList.add('active');
  document.querySelectorAll('#tab-vendas .subnav button').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (nome === 'historico') carregarVendas();
  if (nome === 'clientes') carregarClientes();
}

async function carregarClientes() {
  const q = document.getElementById('cli-busca')?.value.trim() || '';
  clientesCache = await api('/api/clientes' + (q ? `?q=${encodeURIComponent(q)}` : ''));
  atualizarSelectsClientes();
  renderizarTabelaClientes();
}

function atualizarSelectsClientes() {
  const selNova = document.getElementById('v-cliente-id');
  const selFiltro = document.getElementById('vf-cliente');
  const opts = clientesCache.map(c =>
    `<option value="${c.id}">${esc(c.nome)}${c.apelido_myp ? ` (${esc(c.apelido_myp)})` : ''}</option>`
  ).join('');

  if (selNova) {
    const valAtual = selNova.value;
    selNova.innerHTML = '<option value="">-- Cliente avulso / digitar nome --</option>' + opts;
    if (valAtual && clientesCache.some(c => String(c.id) === valAtual)) selNova.value = valAtual;
    aoTrocarClienteVenda();
  }
  if (selFiltro) {
    const valF = selFiltro.value;
    selFiltro.innerHTML = '<option value="">Todos os clientes</option>' + opts;
    if (valF && clientesCache.some(c => String(c.id) === valF)) selFiltro.value = valF;
  }
}

function renderizarTabelaClientes() {
  const tbody = document.getElementById('cli-tbody');
  if (!tbody) return;
  tbody.innerHTML = clientesCache.map(c => `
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

function verVendasDoCliente(clienteId) {
  document.getElementById('vf-cliente').value = String(clienteId);
  abrirSubTabVenda('historico', document.getElementById('subbtn-historico'));
}

function abrirModalCliente(clienteId, selecionarNaVenda = false) {
  selecionarClienteAposSalvar = selecionarNaVenda;
  const cli = clienteId ? clientesCache.find(c => c.id === clienteId) : null;
  document.getElementById('mc-titulo').textContent = cli ? 'Editar Cliente' : 'Novo Cliente';
  document.getElementById('mc-id').value = cli ? cli.id : '';
  document.getElementById('mc-nome').value = cli ? cli.nome : (selecionarNaVenda ? document.getElementById('v-comprador').value.trim() : '');
  document.getElementById('mc-apelido').value = cli ? (cli.apelido_myp || '') : '';
  document.getElementById('mc-whats').value = cli ? (cli.whatsapp || '') : '';
  document.getElementById('mc-cidade').value = cli ? (cli.cidade || '') : '';
  document.getElementById('mc-obs').value = cli ? (cli.observacao || '') : '';
  document.getElementById('modal-cliente').style.display = 'flex';
  document.getElementById('mc-nome').focus();
}

function fecharModalCliente() {
  document.getElementById('modal-cliente').style.display = 'none';
}

async function salvarClienteModal() {
  const id = document.getElementById('mc-id').value;
  const body = {
    nome: document.getElementById('mc-nome').value.trim(),
    apelido_myp: document.getElementById('mc-apelido').value.trim(),
    whatsapp: document.getElementById('mc-whats').value.trim(),
    cidade: document.getElementById('mc-cidade').value.trim(),
    observacao: document.getElementById('mc-obs').value.trim()
  };
  if (!body.nome) return toast('Informe o nome do cliente.', true);

  let salvo;
  if (id) {
    salvo = await api(`/api/clientes/${id}`, { method: 'PATCH', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) });
    toast('Cliente atualizado.');
  } else {
    salvo = await api('/api/clientes', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) });
    toast('Cliente cadastrado.');
  }
  fecharModalCliente();
  await carregarClientes();
  if (selecionarClienteAposSalvar && salvo?.id) {
    document.getElementById('v-cliente-id').value = String(salvo.id);
    document.getElementById('v-comprador').value = '';
    aoTrocarClienteVenda();
  }
}

async function excluirCliente(id) {
  if (!confirm('Excluir este cliente? (As vendas registradas serão mantidas no histórico.)')) return;
  await api(`/api/clientes/${id}`, { method: 'DELETE' });
  toast('Cliente excluído.');
  await carregarClientes();
}

function aoTrocarClienteVenda() {
  const cliId = document.getElementById('v-cliente-id').value;
  const inpAvulso = document.getElementById('v-comprador');
  const chkWrap = document.getElementById('v-salvar-cli-wrap');
  const info = document.getElementById('v-cliente-info');
  if (cliId) {
    const cli = clientesCache.find(c => String(c.id) === cliId);
    inpAvulso.style.display = 'none';
    chkWrap.style.display = 'none';
    info.textContent = cli ? [cli.whatsapp, cli.cidade, cli.observacao].filter(Boolean).join(' • ') : '';
  } else {
    inpAvulso.style.display = 'inline-block';
    chkWrap.style.display = 'inline-block';
    info.textContent = '';
  }
}

function alternarCanalVenda() {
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

let buscaTimer;
function buscarCartasVenda() {
  clearTimeout(buscaTimer);
  const q = document.getElementById('v-busca').value.trim();
  const box = document.getElementById('v-resultados');
  if (q.length < 2) { box.style.display = 'none'; return; }
  buscaTimer = setTimeout(async () => {
    resultadosBuscaVenda = await api('/api/estoque/busca?q=' + encodeURIComponent(q));
    box.style.display = 'block';
    box.innerHTML = resultadosBuscaVenda.map((i, idx) => `
      <div style="padding:7px 10px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;cursor:pointer;"
           onclick="addCarrinhoIdx(${idx})">
        <div>
          <code>${esc(codigoCurto(i.codigo))}</code> <strong>${esc(i.nome)}</strong>
          <span class="muted">(${esc([i.idioma, i.qualidade, i.raridade].filter(Boolean).join(' / '))}) — ${esc(i.colecao)}</span>
          ${i.observacao ? `<br/><span class="text-amber" style="font-size:11px;">Obs/Pasta: ${esc(i.observacao)}</span>` : ''}
        </div>
        <div class="num"><strong class="text-green">${i.quantidade}x</strong> | ${fmtBRL(i.preco_venda_centavos)}</div>
      </div>
    `).join('') || '<div style="padding:10px;" class="muted">Nada encontrado em estoque.</div>';
  }, 200);
}

function addCarrinhoIdx(idx) {
  const item = resultadosBuscaVenda[idx];
  if (!item) return;
  const ex = carrinhoVenda.find(x => x.estoque_item_id === item.id);
  if (ex) {
    if (ex.quantidade < item.quantidade) ex.quantidade++;
    else toast('Quantidade máxima disponível atingida.', true);
  } else {
    carrinhoVenda.push({
      estoque_item_id: item.id,
      codigo: item.codigo,
      nome: item.nome,
      variante: [item.idioma, item.qualidade, item.raridade].filter(Boolean).join(' / '),
      observacao: item.observacao || '',
      max: item.quantidade,
      quantidade: 1,
      preco_unitario_centavos: item.preco_venda_centavos || 0
    });
  }
  document.getElementById('v-busca').value = '';
  document.getElementById('v-resultados').style.display = 'none';
  renderCarrinho();
}

function renderCarrinho() {
  document.getElementById('v-carrinho').innerHTML = carrinhoVenda.map((it, idx) => `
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
            onchange="carrinhoVenda[${idx}].quantidade=Math.max(1, Math.min(${it.max}, parseInt(this.value||'1',10)));recalcularTaxaPct();renderCarrinho();" />
          <button type="button" class="qty-btn" onclick="ajustarQtdCarrinho(${idx}, 1)">+</button>
        </div>
      </td>
      <td class="num"><input type="text" value="${fmtNumInput(it.preco_unitario_centavos)}" style="width:82px;text-align:right;"
        onchange="carrinhoVenda[${idx}].preco_unitario_centavos=parseBRL(this.value);recalcularTaxaPct();renderCarrinho();" /></td>
      <td class="num"><strong>${fmtBRL(it.quantidade * it.preco_unitario_centavos)}</strong></td>
      <td><button class="btn btn-red btn-sm" onclick="carrinhoVenda.splice(${idx},1);recalcularTaxaPct();renderCarrinho();">X</button></td>
    </tr>
  `).join('') || '<tr><td colspan="6" class="muted">Nenhuma carta adicionada. Use a barra de busca acima.</td></tr>';
  recalcularTaxaPct();
}

function ajustarQtdCarrinho(idx, delta) {
  const it = carrinhoVenda[idx];
  if (!it) return;
  it.quantidade = Math.max(1, Math.min(it.max, it.quantidade + delta));
  recalcularTaxaPct();
  renderCarrinho();
}

function recalcularTaxaPct() {
  const subtotal = carrinhoVenda.reduce((s, i) => s + i.quantidade * i.preco_unitario_centavos, 0);
  const desc = parseBRL(document.getElementById('v-desconto').value);
  const base = Math.max(0, subtotal - desc);
  if (document.getElementById('v-canal').value === 'MYP') {
    const pct = parseFloat(document.getElementById('v-taxa-pct').value || '0');
    document.getElementById('v-taxa-rs').value = fmtNumInput(Math.round(base * (pct / 100)));
  }
  atualizarResumoVenda();
}

function atualizarResumoVenda() {
  const subtotal = carrinhoVenda.reduce((s, i) => s + i.quantidade * i.preco_unitario_centavos, 0);
  const desc = parseBRL(document.getElementById('v-desconto').value);
  const taxa = parseBRL(document.getElementById('v-taxa-rs').value);
  const fRec = parseBRL(document.getElementById('v-frete-rec').value);
  const fPag = parseBRL(document.getElementById('v-frete-pago').value);
  const emb = parseBRL(document.getElementById('v-emb').value);
  const saldoFrete = fRec - fPag - emb;
  const liq = subtotal - desc - taxa + saldoFrete;
  const totalItens = carrinhoVenda.reduce((s, i) => s + i.quantidade, 0);
  document.getElementById('v-resumo-valores').innerHTML =
    `${totalItens} carta(s) | Subtotal: ${fmtBRL(subtotal)}` +
    (desc > 0 ? ` | Desc: -${fmtBRL(desc)}` : '') +
    ` | Saldo Frete: <span class="${saldoFrete >= 0 ? 'text-green' : 'text-red'}">${fmtBRL(saldoFrete)}</span>` +
    ` | Líquido: <span class="text-green">${fmtBRL(liq)}</span>`;
}

async function salvarVenda() {
  if (!carrinhoVenda.length) return toast('Adicione ao menos uma carta.', true);
  const cliVal = document.getElementById('v-cliente-id').value;
  await api('/api/vendas', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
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
      itens: carrinhoVenda.map(i => ({ estoque_item_id: i.estoque_item_id, quantidade: i.quantidade, preco_unitario_centavos: i.preco_unitario_centavos }))
    })
  });
  // Limpa o formulário após salvar
  carrinhoVenda = [];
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

let vendasTimer;
function carregarVendasDebounced() {
  clearTimeout(vendasTimer);
  vendasTimer = setTimeout(carregarVendas, 220);
}

function limparFiltrosVendas() {
  ['vf-q', 'vf-cliente', 'vf-canal', 'vf-status', 'vf-ini', 'vf-fim'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  carregarVendas();
}

function exportarVendasCSV() {
  const qs = obterParamsFiltroVendas();
  window.location.href = '/api/vendas/exportar-csv' + (qs ? '?' + qs : '');
}

async function carregarVendas() {
  const qs = obterParamsFiltroVendas();
  const data = await api('/api/vendas' + (qs ? '?' + qs : ''));
  vendasCache = data.vendas || [];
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

  document.getElementById('v-historico').innerHTML = vendasCache.map(v => {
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

function abrirDetalheVenda(vendaId) {
  const v = vendasCache.find(x => x.id === vendaId);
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
        <button class="btn ${proxStatus === 'PAGO' ? 'btn-green' : 'btn-amber'}" onclick="alternarStatusVenda(${v.id}, '${proxStatus}', true)">
          ${proxStatus === 'PAGO' ? 'Marcar como PAGO' : 'Marcar como PENDENTE'}
        </button>
      </div>
      <button class="btn btn-red" onclick="excluirVenda(${v.id}, true)">Estornar Venda</button>
    </div>
  `;
  document.getElementById('modal-venda-detalhe').style.display = 'flex';
}

function fecharModalVendaDetalhe() {
  document.getElementById('modal-venda-detalhe').style.display = 'none';
}

async function alternarStatusVenda(vendaId, novoStatus, reabrir = false) {
  await api(`/api/vendas/${vendaId}`, {
    method: 'PATCH', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ status_pagamento: novoStatus })
  });
  toast(`Venda #${vendaId} marcada como ${novoStatus}.`);
  await carregarClientes();
  await carregarVendas();
  if (reabrir) abrirDetalheVenda(vendaId);
}

async function salvarObsVenda(vendaId) {
  const obs = document.getElementById('vd-obs-edit').value.trim();
  await api(`/api/vendas/${vendaId}`, {
    method: 'PATCH', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ observacao: obs })
  });
  toast('Observação atualizada.');
  await carregarVendas();
  abrirDetalheVenda(vendaId);
}

async function copiarResumoWhatsApp(vendaId) {
  const v = vendasCache.find(x => x.id === vendaId);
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
    v.observacao ? `Obs: ${v.observacao}` : ''
  ].filter(Boolean);
  await navigator.clipboard.writeText(linhas.join('\n'));
  toast('Resumo copiado para colar no WhatsApp.');
}

async function excluirVenda(id, fecharModal = false) {
  if (!confirm('Estornar esta venda e devolver as cartas ao estoque?')) return;
  await api(`/api/vendas/${id}`, { method: 'DELETE' });
  if (fecharModal) fecharModalVendaDetalhe();
  toast('Venda estornada.');
  await carregarClientes();
  await carregarVendas();
}

// ---------- COMPRAS & DESPESAS ----------
async function carregarCompras() {
  const lista = await api('/api/compras');
  document.getElementById('cp-lista').innerHTML = lista.map(c => `
    <tr>
      <td>${c.data}</td><td><span class="badge b-blue">${c.tipo}</span></td>
      <td>${esc(c.descricao)} ${c.colecao_nome ? `<span class="muted">(${esc(c.colecao_nome)})</span>` : ''}</td>
      <td class="num">${fmtBRL(c.valor_total_centavos)}</td>
      <td><button class="btn btn-red btn-sm" onclick="excluirCompra(${c.id})">X</button></td>
    </tr>
  `).join('');
}
async function salvarCompra() {
  const val = parseBRL(document.getElementById('cp-val').value);
  const desc = document.getElementById('cp-desc').value.trim();
  if (!desc || val <= 0) return toast('Informe descrição e valor.', true);
  const colVal = document.getElementById('cp-colecao').value;
  await api('/api/compras', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      data: document.getElementById('cp-data').value,
      tipo: document.getElementById('cp-tipo').value,
      descricao: desc,
      colecao_id: colVal ? parseInt(colVal, 10) : null,
      valor_total_centavos: val
    })
  });
  document.getElementById('cp-desc').value = '';
  document.getElementById('cp-val').value = '';
  toast('Compra lançada.');
  await carregarCompras();
}
async function excluirCompra(id) {
  await api(`/api/compras/${id}`, { method: 'DELETE' });
  await carregarCompras();
}

async function carregarDespesas() {
  const lista = await api('/api/despesas');
  document.getElementById('dp-lista').innerHTML = lista.map(d => `
    <tr>
      <td>${d.data}</td><td><span class="badge b-amber">${d.categoria}</span></td>
      <td>${esc(d.descricao)}</td>
      <td class="num">${fmtBRL(d.valor_centavos)}</td>
      <td><button class="btn btn-red btn-sm" onclick="excluirDespesa(${d.id})">X</button></td>
    </tr>
  `).join('');
}
async function salvarDespesa() {
  const val = parseBRL(document.getElementById('dp-val').value);
  const desc = document.getElementById('dp-desc').value.trim();
  if (!desc || val <= 0) return toast('Informe descrição e valor.', true);
  await api('/api/despesas', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      data: document.getElementById('dp-data').value,
      categoria: document.getElementById('dp-cat').value,
      descricao: desc,
      valor_centavos: val
    })
  });
  document.getElementById('dp-desc').value = '';
  document.getElementById('dp-val').value = '';
  toast('Despesa lançada.');
  await carregarDespesas();
}
async function excluirDespesa(id) {
  await api(`/api/despesas/${id}`, { method: 'DELETE' });
  await carregarDespesas();
}
async function importarLogSyncRapido(inputEl) {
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
  } finally {
    inputEl.value = '';
  }
}

async function carregarSyncLogs() {
  const body = document.getElementById('sync-logs-body');
  if (!body) return;
  const logs = await api('/api/sync-logs');
  body.innerHTML = logs.map(l => {
    const problemas = (l.detalhes || []).filter(d => d.resultado !== 'OK' && d.resultado !== 'IGNORADA_JA_ZERADA');
    const resumoProb = problemas.length
      ? problemas.map(p => `<span class="badge b-amber">${esc(codigoCurto(p.codigo))} (${esc(p.variante)}): ${esc(p.resultado)}</span>`).join(' ')
      : '<span class="text-green">Tudo confirmado sem pendências</span>';
    return `<tr>
      <td class="nowrap">${esc(l.data_hora)}</td>
      <td>${esc(l.colecao_nome || l.colecao_slug)}</td>
      <td class="num text-green"><strong>${l.total_ok}</strong></td>
      <td class="num text-amber">${l.total_pendentes}</td>
      <td class="num text-red">${l.total_falhas}</td>
      <td>${resumoProb}</td>
    </tr>`;
  }).join('') || '<tr><td colspan="6" class="muted">Nenhum log de sincronização importado ainda.</td></tr>';
}
alternarCanalVenda();
carregarDashboard();
carregarColecoes();