import { api, atualizarBadgesGlobais, codigoCurto, comBotaoCarregando, esc, fmtBRL, toast } from './api.js';
import { carregarColecoes } from './estoque.js';
import { state } from './state.js';

export function inicializarDropzoneImportacao() {
  const dz = document.getElementById('imp-dropzone');
  const fileEl = document.getElementById('imp-file');
  const lbl = document.getElementById('imp-dropzone-label');
  if (!dz || !fileEl || !lbl) return;

  const atualizarLabel = () => {
    if (fileEl.files && fileEl.files.length) {
      lbl.innerHTML = `Arquivo: <strong>${esc(fileEl.files[0].name)}</strong>`;
    } else {
      lbl.innerHTML = 'Arraste o CSV aqui ou <strong>clique para selecionar</strong>';
    }
  };

  dz.addEventListener('click', () => fileEl.click());
  dz.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileEl.click(); }
  });
  fileEl.addEventListener('change', atualizarLabel);
  dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('dragover'); });
  dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
  dz.addEventListener('drop', (e) => {
    e.preventDefault();
    dz.classList.remove('dragover');
    if (e.dataTransfer?.files?.length) {
      const dt = new DataTransfer();
      dt.items.add(e.dataTransfer.files[0]);
      fileEl.files = dt.files;
      atualizarLabel();
    }
  });
}

export async function enviarCSV(btn) {
  const fileEl = document.getElementById('imp-file');
  if (!fileEl.files.length) return toast('Selecione um arquivo CSV.', true);
  await comBotaoCarregando(btn, async () => {
    const fd = new FormData();
    fd.append('file', fileEl.files[0]);
    fd.append('colecao_id_manual', document.getElementById('imp-colecao-id').value);
    fd.append('colecao_slug_manual', document.getElementById('imp-slug').value.trim());

    const res = await api('/api/importar/csv', { method: 'POST', body: fd });
    fileEl.value = '';
    const lbl = document.getElementById('imp-dropzone-label');
    if (lbl) lbl.innerHTML = 'Arraste o CSV aqui ou <strong>clique para selecionar</strong>';

    document.getElementById('imp-yugi-card').style.display = 'none';
    document.getElementById('imp-diff-card').style.display = 'none';

    if (res.tipo === 'YUGIPEDIA_PREVIEW') {
      abrirPreviewYugipedia(res);
    } else if (res.tipo === 'ESTOQUE_DIFF') {
      state.diffAtual = res;
      document.getElementById('imp-feedback').innerHTML = `<span class="badge b-blue">Análise concluída para ${esc(res.colecao_slug)}: ${res.diffs.length} registros comparados.</span>`;
      document.getElementById('imp-diff-card').style.display = 'block';
      document.getElementById('imp-diff-body').innerHTML = res.diffs.map((d, idx) => {
        const checked = (d.status_diff === 'NOVO_NO_MYP' || d.status_diff === 'DIVERGENTE' || d.status_diff === 'IGUAL') ? 'checked' : '';
        const badgeCls = d.status_diff === 'IGUAL' ? 'b-green' : (d.status_diff === 'SOMENTE_LOCAL' ? 'b-red' : 'b-amber');
        const acaoLbl = {
          criar: 'Criar local',
          atualizar_local: 'Sobrescrever local c/ MYP',
          vincular_id: 'Vincular ID MYP',
          zerar_local: 'Zerar local (esgotou no MYP)',
        }[d.acao_sugerida];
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
      atualizarBadgesGlobais();
    } else {
      document.getElementById('imp-feedback').innerHTML = `<span class="badge b-green">${esc(res.mensagem)}</span>`;
      toast(res.mensagem);
      await carregarColecoes();
      atualizarBadgesGlobais();
    }
  });
}

function abrirPreviewYugipedia(res) {
  state.yugiPreviewAtual = res;
  state.yugiMapaCustom = {};
  (res.raridades_nao_mapeadas || []).forEach(r => { state.yugiMapaCustom[r] = '__MANTER__'; });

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
  const naoMap = state.yugiPreviewAtual?.raridades_nao_mapeadas || [];
  const opMyp = state.yugiPreviewAtual?.opcoes_raridades_myp || [];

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
        const atual = state.yugiMapaCustom[r] || '__MANTER__';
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
  const opMyp = state.yugiPreviewAtual.opcoes_raridades_myp || [];
  const origs = it.raridades_originais || [];
  const mapAuto = it.raridades_mapeadas || [];
  const novas = [];

  origs.forEach((orig, idx) => {
    const custom = state.yugiMapaCustom[orig];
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

export function definirMapaRaridade(orig, destino) {
  state.yugiMapaCustom[orig] = destino;
  state.yugiPreviewAtual.itens.forEach(it => recalcularRaridadesItemYugi(it));
  renderizarPreviewYugipedia();
}

export function trocarMatchYugipedia(itemIdx, yugiIdxStr) {
  const it = state.yugiPreviewAtual.itens[itemIdx];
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
    const ye = state.yugiPreviewAtual.yugipedia_entradas.find(e => String(e.idx) === yugiIdxStr);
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

export function trocarRaridadePadraoYugi(itemIdx, val) {
  const it = state.yugiPreviewAtual.itens[itemIdx];
  it._raridade_padrao = val;
  if (val && !it._raridades_finais.includes(val)) {
    it._raridades_finais.unshift(val);
  }
}

export function alternarAplicarYugi(itemIdx, checked) {
  state.yugiPreviewAtual.itens[itemIdx]._aplicar = checked;
}

export function marcarTodosYugi(marcar) {
  if (!state.yugiPreviewAtual) return;
  state.yugiPreviewAtual.itens.forEach(it => {
    it._aplicar = marcar ? (it._raridades_finais.length > 0 || Boolean(it._raridade_padrao)) : false;
  });
  renderizarPreviewYugipedia();
}

export function renderizarPreviewYugipedia() {
  if (!state.yugiPreviewAtual) return;
  const soProb = document.getElementById('yugi-so-problemas').checked;
  const opMyp = state.yugiPreviewAtual.opcoes_raridades_myp || [];
  const entradas = state.yugiPreviewAtual.yugipedia_entradas || [];

  const rows = [];
  state.yugiPreviewAtual.itens.forEach((it, idx) => {
    if (soProb && it.status === 'OK') return;

    const badgeCls = it.status === 'OK' ? 'b-green' : (it.status === 'ATENCAO' ? 'b-amber' : 'b-red');
    const rarsFinais = it._raridades_finais || [];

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

export async function aplicarYugipediaConfirmado(btn) {
  if (!state.yugiPreviewAtual) return;
  const selecionados = state.yugiPreviewAtual.itens
    .filter(it => it._aplicar && (it._raridades_finais.length > 0 || it._raridade_padrao))
    .map(it => ({
      catalogo_id: it.catalogo_id,
      raridade_padrao: it._raridade_padrao,
      raridades_possiveis: it._raridades_finais,
      atualizar_linhas_estoque: !it.ja_no_myp,
    }));

  if (!selecionados.length) return toast('Nenhuma carta marcada para aplicar.', true);

  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/importar/yugipedia/aplicar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ colecao_id: state.yugiPreviewAtual.colecao_id, itens: selecionados }),
    });

    toast(`Reconciliação aplicada: ${res.aplicados} carta(s) no catálogo, ${res.linhas_atualizadas} linha(s) de estoque corrigidas.`);
    document.getElementById('imp-yugi-card').style.display = 'none';
    state.yugiPreviewAtual = null;
    await carregarColecoes();
    atualizarBadgesGlobais();
  });
}

export function marcarDiffs(soDivergentes) {
  document.querySelectorAll('.chk-diff').forEach(chk => {
    const d = state.diffAtual.diffs[parseInt(chk.dataset.idx, 10)];
    chk.checked = soDivergentes ? (d.status_diff !== 'SOMENTE_LOCAL') : false;
  });
}

export async function aplicarConciliacao(btn) {
  const selecionados = [];
  document.querySelectorAll('.chk-diff:checked').forEach(chk => {
    const d = state.diffAtual.diffs[parseInt(chk.dataset.idx, 10)];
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
      med_preco_centavos: d.med_preco_centavos,
    });
  });
  if (!selecionados.length) return toast('Nenhum item marcado.', true);
  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/importar/estoque/aplicar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ colecao_id: state.diffAtual.colecao_id, itens: selecionados }),
    });
    toast(`${res.aplicados} registro(s) conciliados com sucesso.`);
    document.getElementById('imp-diff-card').style.display = 'none';
    await carregarColecoes();
    atualizarBadgesGlobais();
  });
}

export async function carregarSyncLogs() {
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
