import { api, codigoCurto, comBotaoCarregando, esc, fmtBRL, toast } from './api.js';
import { criarReservaRapida } from './reservas.js';
import { adicionarItensAoCarrinhoExterno } from './vendas.js';

let resultadoAtual = null;
let selecoes = []; // [{ candIdx: number, qtd: number }]
let filtroResultadoAtual = 'todas'; // 'todas' | 'disponiveis' | 'faltantes'

const STATUS_BADGE = {
  ENCONTRADA: { cls: 'b-green', label: 'Encontrada' },
  PARCIAL: { cls: 'b-amber', label: 'Parcial' },
  NAO_ENCONTRADA: { cls: 'b-red', label: 'Não encontrada' },
  YDK_PASSCODE: { cls: 'b-amber', label: 'Passcode .ydk' },
};

export function carregarArquivoDecklist(inputEl) {
  const file = inputEl?.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const el = document.getElementById('dl-texto');
    if (el) el.value = String(reader.result || '');
    inputEl.value = '';
    toast(`Arquivo "${file.name}" carregado.`);
  };
  reader.onerror = () => {
    toast('Não foi possível ler o arquivo.', true);
    inputEl.value = '';
  };
  reader.readAsText(file, 'utf-8');
}

export function limparDecklist() {
  resultadoAtual = null;
  selecoes = [];
  const txt = document.getElementById('dl-texto');
  if (txt) txt.value = '';
  document.getElementById('dl-ydk-aviso').style.display = 'none';
  document.getElementById('dl-resumo').style.display = 'none';
  const abasEl = document.getElementById('dl-abas-filtro');
  if (abasEl) abasEl.style.display = 'none';
  document.getElementById('dl-resultado-wrap').style.display = 'none';
  document.getElementById('dl-tbody').innerHTML = '';
  document.getElementById('dl-total-selecionado').innerHTML = '';
  filtroResultadoAtual = 'todas';
}

export function filtrarResultadoDecklist(aba) {
  filtroResultadoAtual = aba || 'todas';
  renderizarResultadoDecklist();
}

export async function cruzarListaEstoque(btn = null) {
  const texto = (document.getElementById('dl-texto')?.value || '').trim();
  if (!texto) {
    toast('Cole uma lista ou carregue um arquivo .txt/.ydk primeiro.', true);
    return;
  }
  const apenasComPreco = Boolean(document.getElementById('dl-apenas-preco')?.checked);

  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/estoque/casar-lista', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ texto, apenas_com_preco: apenasComPreco }),
    });
    resultadoAtual = res;
    selecoes = (res.itens || []).map(it => {
      const cands = it.candidatos || [];
      if (!cands.length) return { candIdx: -1, qtd: 0 };
      const primeiro = cands[0];
      return {
        candIdx: 0,
        qtd: Math.min(it.qtd_pedida || 1, primeiro.quantidade || 0),
      };
    });
    renderizarResultadoDecklist();
  });
}

function formatarOpcaoCandidato(c) {
  const variante = [c.idioma, c.qualidade, c.raridade].filter(Boolean).join(' / ');
  const obs = c.observacao ? ` [${c.observacao}]` : '';
  const preco = c.preco_venda_centavos ? fmtBRL(c.preco_venda_centavos) : 'Sem preço';
  return `${codigoCurto(c.codigo)} • ${c.nome}${variante ? ` (${variante})` : ''} — ${c.colecao_nome}${obs} • ${c.quantidade}x • ${preco}`;
}

function atualizarTotaisDecklist() {
  let qtdTotal = 0;
  let valorTotal = 0;
  let semPreco = 0;

  (resultadoAtual?.itens || []).forEach((it, idx) => {
    const sel = selecoes[idx];
    if (!sel || sel.candIdx < 0 || sel.qtd <= 0) return;
    const cand = it.candidatos?.[sel.candIdx];
    if (!cand) return;
    qtdTotal += sel.qtd;
    if (cand.preco_venda_centavos) {
      valorTotal += sel.qtd * cand.preco_venda_centavos;
    } else {
      semPreco += 1;
    }
  });

  const el = document.getElementById('dl-total-selecionado');
  if (el) {
    const avisoSemPreco = semPreco > 0 ? ` <span class="text-amber">(${semPreco} item(ns) sem preço)</span>` : '';
    el.innerHTML = `Selecionado: <strong>${qtdTotal} un.</strong> • Total: <strong class="text-green">${fmtBRL(valorTotal)}</strong>${avisoSemPreco}`;
  }
}

export function renderizarResultadoDecklist() {
  if (!resultadoAtual) return;
  const r = resultadoAtual.resumo || {};

  const avisoYdk = document.getElementById('dl-ydk-aviso');
  avisoYdk.style.display = r.ydk_passcodes > 0 ? 'block' : 'none';

  const resumoEl = document.getElementById('dl-resumo');
  resumoEl.style.display = 'flex';
  resumoEl.innerHTML = `
    <span>Linhas: <strong>${r.total_linhas || 0}</strong></span>
    <span class="text-green">Encontradas: <strong>${r.encontradas || 0}</strong></span>
    <span class="text-amber">Parciais: <strong>${r.parciais || 0}</strong></span>
    <span class="text-red">Não encontradas: <strong>${r.nao_encontradas || 0}</strong></span>
    ${r.ydk_passcodes ? `<span class="text-amber">Passcodes .ydk: <strong>${r.ydk_passcodes}</strong></span>` : ''}
    <span>Unidades atendíveis: <strong>${r.total_unidades_atendiveis || 0}</strong></span>
    <span>Subtotal estimado: <strong>${fmtBRL(r.subtotal_estimado_centavos || 0)}</strong></span>
  `;

  const wrap = document.getElementById('dl-resultado-wrap');
  const tbody = document.getElementById('dl-tbody');
  const itens = resultadoAtual.itens || [];
  const totalDisp = itens.filter(it => it.status === 'ENCONTRADA' || it.status === 'PARCIAL').length;
  const totalFalt = itens.filter(it => it.status === 'NAO_ENCONTRADA' || it.status === 'YDK_PASSCODE').length;

  const abasEl = document.getElementById('dl-abas-filtro');
  if (abasEl) {
    abasEl.style.display = itens.length ? 'flex' : 'none';
    abasEl.innerHTML = `
      <button type="button" class="visao-pill ${filtroResultadoAtual === 'todas' ? 'active' : ''}" onclick="filtrarResultadoDecklist('todas')">Todas (${itens.length})</button>
      <button type="button" class="visao-pill ${filtroResultadoAtual === 'disponiveis' ? 'active' : ''}" onclick="filtrarResultadoDecklist('disponiveis')">Disponíveis / Parciais (${totalDisp})</button>
      <button type="button" class="visao-pill ${filtroResultadoAtual === 'faltantes' ? 'active' : ''}" onclick="filtrarResultadoDecklist('faltantes')">Faltantes (${totalFalt})</button>
    `;
  }

  if (!itens.length) {
    wrap.style.display = 'none';
    tbody.innerHTML = '';
    return;
  }

  const filtrados = itens
    .map((it, idx) => ({ it, idx }))
    .filter(({ it }) => {
      if (filtroResultadoAtual === 'disponiveis') return it.status === 'ENCONTRADA' || it.status === 'PARCIAL';
      if (filtroResultadoAtual === 'faltantes') return it.status === 'NAO_ENCONTRADA' || it.status === 'YDK_PASSCODE';
      return true;
    });

  wrap.style.display = 'block';
  tbody.innerHTML = filtrados.map(({ it, idx }) => {
    const st = STATUS_BADGE[it.status] || { cls: 'b-amber', label: it.status };
    const cands = it.candidatos || [];
    const sel = selecoes[idx] || { candIdx: -1, qtd: 0 };
    const cand = sel.candIdx >= 0 ? cands[sel.candIdx] : null;

    let seletorHtml = '<span class="muted">Sem estoque disponível</span>';
    if (it.status === 'YDK_PASSCODE') {
      seletorHtml = '<span class="muted">Passcode numérico (.ydk) — converta para nome ou código</span>';
    } else if (cands.length) {
      seletorHtml = `
        <select style="width:100%;max-width:520px;" onchange="trocarCandidatoDecklist(${idx}, this.value)">
          ${cands.map((c, cIdx) => `<option value="${cIdx}" ${cIdx === sel.candIdx ? 'selected' : ''}>${esc(formatarOpcaoCandidato(c))}</option>`).join('')}
        </select>
      `;
    }

    const maxQtd = cand ? cand.quantidade : 0;
    const qtdAtual = cand ? sel.qtd : 0;
    const unit = cand?.preco_venda_centavos ?? null;
    const totLinha = unit !== null ? unit * qtdAtual : null;

    return `
      <tr>
        <td>
          <strong>${it.qtd_pedida}x</strong> ${esc(it.termo)}
          ${it.linha_original !== it.termo ? `<div class="muted" style="font-size:11px;">${esc(it.linha_original)}</div>` : ''}
        </td>
        <td class="nowrap"><span class="badge ${st.cls}">${esc(st.label)}</span></td>
        <td>${seletorHtml}</td>
        <td style="text-align:center;" class="nowrap">
          ${cand ? `<input type="number" min="0" max="${maxQtd}" value="${qtdAtual}" style="width:64px;text-align:center;" onchange="atualizarQtdDecklist(${idx}, this.value)" /> <span class="muted" style="font-size:11px;">/ ${maxQtd}</span>` : '—'}
        </td>
        <td class="num nowrap">${unit !== null ? fmtBRL(unit) : '—'}</td>
        <td class="num nowrap"><strong>${totLinha !== null ? fmtBRL(totLinha) : '—'}</strong></td>
      </tr>
    `;
  }).join('') || '<tr><td colspan="6" class="muted" style="text-align:center;">Nenhum item neste filtro.</td></tr>';

  atualizarTotaisDecklist();
}

export function trocarCandidatoDecklist(idx, candIdxStr) {
  const it = resultadoAtual?.itens?.[idx];
  const sel = selecoes[idx];
  if (!it || !sel) return;
  const cIdx = parseInt(candIdxStr, 10);
  const cand = it.candidatos?.[cIdx];
  if (!cand) return;
  sel.candIdx = cIdx;
  sel.qtd = Math.min(it.qtd_pedida || 1, cand.quantidade || 0);
  renderizarResultadoDecklist();
}

export function atualizarQtdDecklist(idx, valStr) {
  const it = resultadoAtual?.itens?.[idx];
  const sel = selecoes[idx];
  if (!it || !sel || sel.candIdx < 0) return;
  const cand = it.candidatos?.[sel.candIdx];
  if (!cand) return;
  const parsed = parseInt(valStr || '0', 10);
  sel.qtd = Math.max(0, Math.min(cand.quantidade, Number.isFinite(parsed) ? parsed : 0));
  renderizarResultadoDecklist();
}

function coletarItensSelecionados() {
  const selecionados = [];
  (resultadoAtual?.itens || []).forEach((it, idx) => {
    const sel = selecoes[idx];
    if (!sel || sel.candIdx < 0 || sel.qtd <= 0) return;
    const cand = it.candidatos?.[sel.candIdx];
    if (!cand) return;
    selecionados.push({
      estoque_item_id: cand.estoque_item_id,
      codigo: cand.codigo,
      nome: cand.nome,
      variante: [cand.idioma, cand.qualidade, cand.raridade].filter(Boolean).join(' / '),
      observacao: cand.observacao || '',
      max: cand.quantidade,
      quantidade: sel.qtd,
      preco_unitario_centavos: cand.preco_venda_centavos || 0,
    });
  });
  return selecionados;
}

export async function copiarOrcamentoDecklist() {
  const itens = coletarItensSelecionados();
  if (!itens.length) {
    toast('Nenhum item com quantidade > 0 selecionado para orçamento.', true);
    return;
  }

  let total = 0;
  const linhas = ['*Orçamento de Cartas — Controle YGO*'];
  for (const it of itens) {
    const sub = it.quantidade * it.preco_unitario_centavos;
    total += sub;
    const det = [codigoCurto(it.codigo), it.variante].filter(Boolean).join(' • ');
    const precoStr = it.preco_unitario_centavos > 0 ? fmtBRL(sub) : 'A combinar';
    linhas.push(`• ${it.quantidade}x ${it.nome} (${det}) — ${precoStr}`);
  }
  linhas.push(`*Total:* ${fmtBRL(total)}`);

  const faltantes = (resultadoAtual?.itens || []).filter(i => i.status === 'NAO_ENCONTRADA');
  if (faltantes.length) {
    linhas.push('');
    linhas.push(`_Indisponíveis no momento (${faltantes.length}):_ ${faltantes.map(f => f.termo).join(', ')}`);
  }

  try {
    await navigator.clipboard.writeText(linhas.join('\n'));
    toast('Orçamento copiado para a área de transferência!');
  } catch {
    toast('Não foi possível copiar automaticamente.', true);
  }
}

export function enviarDecklistParaVenda() {
  const itens = coletarItensSelecionados();
  if (!itens.length) {
    toast('Nenhum item com quantidade > 0 selecionado.', true);
    return;
  }
  const qtdAdicionada = adicionarItensAoCarrinhoExterno(itens);
  toast(`${qtdAdicionada} unidade(s) enviada(s) para o carrinho de Nova Venda.`);
}

export async function copiarFaltantesDecklist() {
  const faltantes = (resultadoAtual?.itens || []).filter(i => i.status === 'NAO_ENCONTRADA' || i.status === 'YDK_PASSCODE');
  if (!faltantes.length) {
    toast('Nenhuma carta faltante na lista atual.');
    return;
  }
  const linhas = [
    '*Cartas Faltantes (Wantlist):*',
    ...faltantes.map(f => `• ${f.qtd_pedida}x ${f.termo}`),
  ];
  try {
    await navigator.clipboard.writeText(linhas.join('\n'));
    toast(`${faltantes.length} item(ns) faltante(s) copiado(s) para WhatsApp!`);
  } catch {
    toast('Não foi possível copiar automaticamente.', true);
  }
}

export async function criarReservaDecklist(btn) {
  const itens = coletarItensSelecionados();
  if (!itens.length) {
    toast('Nenhum item com quantidade > 0 selecionado.', true);
    return;
  }
  await comBotaoCarregando(btn, async () => {
    await criarReservaRapida({ itens });
  });
}
