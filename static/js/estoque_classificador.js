import {
  api,
  atualizarBadgesGlobais,
  carregarPastas,
  codigoCurto,
  comBotaoCarregando,
  esc,
  fmtBRL,
  fmtNumInput,
  parseBRL,
  toast,
} from './api.js';
import { carregarItensColecao } from './estoque.js';
import { exibirFeedbackUndoLote } from './estoque_lote.js';
import { state } from './state.js';

let _regrasAtuais = [];
let _regrasPadrao = [];
let _simulacaoAtual = null;
let _itensMarcados = new Set();

function obterColecaoSelecionadaInfo() {
  const sel = document.getElementById('est-colecao');
  const val = sel ? sel.value : '__ALL__';
  if (!val || val === '__ALL__') {
    return { colecaoId: null, rotulo: 'Todas as coleções' };
  }
  const col = state.colecoesCache.find(c => String(c.id) === val);
  return { colecaoId: parseInt(val, 10), rotulo: col ? col.nome_exibicao : `Coleção #${val}` };
}

function renderizarRegrasClassificador() {
  const tbody = document.getElementById('clf-regras-tbody');
  if (!tbody) return;
  tbody.innerHTML = _regrasAtuais.map((r, idx) => {
    let condHtml = '<span class="muted">Fallback restante</span>';
    if (r.id === 'foil' || Array.isArray(r.raridades_termos)) {
      const termos = (r.raridades_termos || []).join(', ');
      condHtml = `<input type="text" class="clf-inp-termos" data-idx="${idx}" value="${esc(termos)}" placeholder="Termos separados por vírgula" style="width:100%;min-width:180px;" />`;
    } else if (r.preco_min_centavos != null || r.preco_max_centavos != null) {
      const minVal = r.preco_min_centavos != null ? fmtNumInput(r.preco_min_centavos) : '';
      const maxVal = r.preco_max_centavos != null ? fmtNumInput(r.preco_max_centavos) : '';
      condHtml = `
        <div class="row" style="gap:6px;">
          <label class="muted">Mín R$: <input type="text" inputmode="decimal" class="clf-inp-min" data-idx="${idx}" value="${esc(minVal)}" style="width:68px;text-align:right;" /></label>
          ${r.id === 'bulk' || r.preco_max_centavos != null
            ? `<label class="muted">Máx R$: <input type="text" inputmode="decimal" class="clf-inp-max" data-idx="${idx}" value="${esc(maxVal)}" style="width:68px;text-align:right;" /></label>`
            : ''}
        </div>
      `;
    }
    return `
      <tr>
        <td style="text-align:center;"><input type="checkbox" class="clf-inp-ativa" data-idx="${idx}" ${r.ativa ? 'checked' : ''} /></td>
        <td><strong>${esc(r.nome)}</strong></td>
        <td>${condHtml}</td>
        <td><input type="text" class="clf-inp-destino" data-idx="${idx}" value="${esc(r.destino)}" style="width:110px;" /></td>
      </tr>
    `;
  }).join('');
}

function coletarRegrasDoModal() {
  return _regrasAtuais.map((orig, idx) => {
    const ativaEl = document.querySelector(`.clf-inp-ativa[data-idx="${idx}"]`);
    const destEl = document.querySelector(`.clf-inp-destino[data-idx="${idx}"]`);
    const termosEl = document.querySelector(`.clf-inp-termos[data-idx="${idx}"]`);
    const minEl = document.querySelector(`.clf-inp-min[data-idx="${idx}"]`);
    const maxEl = document.querySelector(`.clf-inp-max[data-idx="${idx}"]`);

    const regra = {
      id: orig.id,
      nome: orig.nome,
      ativa: ativaEl ? ativaEl.checked : orig.ativa,
      destino: (destEl ? destEl.value : orig.destino).trim() || orig.destino,
    };
    if (termosEl) {
      regra.raridades_termos = termosEl.value.split(',').map(s => s.trim()).filter(Boolean);
    }
    if (minEl) {
      regra.preco_min_centavos = parseBRL(minEl.value);
    }
    if (maxEl) {
      regra.preco_max_centavos = maxEl.value.trim() ? parseBRL(maxEl.value) : null;
    }
    return regra;
  });
}

function chaveGrupo(pasta, regraId) {
  return `${regraId}::${pasta}`;
}

function atualizarBotaoAplicar() {
  const btn = document.getElementById('btn-clf-aplicar');
  if (!btn) return;
  const n = _itensMarcados.size;
  btn.textContent = `Aplicar Pastas (${n})`;
  btn.disabled = n <= 0;
}

function renderizarRevisaoClassificador() {
  const wrap = document.getElementById('clf-resultado-wrap');
  const resumoEl = document.getElementById('clf-resumo');
  const gruposEl = document.getElementById('clf-grupos');
  const tbody = document.getElementById('clf-tbody');
  if (!wrap || !resumoEl || !gruposEl || !tbody) return;

  if (!_simulacaoAtual) {
    wrap.style.display = 'none';
    atualizarBotaoAplicar();
    return;
  }

  wrap.style.display = 'block';
  const { total_analisados, total_sugestoes, ficarao_pendentes_myp, grupos, sugestoes } = _simulacaoAtual;
  resumoEl.innerHTML = `
    <span>Analisadas: <strong>${total_analisados}</strong></span>
    <span>Sugestões: <strong>${total_sugestoes} carta(s) serão organizadas</strong></span>
    <span>Pendentes MYP: <strong class="text-green">${ficarao_pendentes_myp} ficarão pendentes no MYP</strong></span>
  `;

  if (!sugestoes.length) {
    gruposEl.innerHTML = '';
    tbody.innerHTML = '<tr><td colspan="6" class="muted" style="text-align:center;padding:12px;">Nenhuma carta precisa de organização com os filtros e regras atuais.</td></tr>';
    atualizarBotaoAplicar();
    return;
  }

  gruposEl.innerHTML = grupos.map(g => {
    const itensGrupo = sugestoes.filter(s => s.pasta_sugerida === g.pasta_sugerida && s.regra_id === g.regra_id);
    const todosMarcados = itensGrupo.length > 0 && itensGrupo.every(s => _itensMarcados.has(s.estoque_item_id));
    return `
      <label class="clf-grupo-chip">
        <input type="checkbox" ${todosMarcados ? 'checked' : ''}
          onchange="alternarGrupoClassificador('${esc(g.regra_id)}', '${esc(g.pasta_sugerida)}', this.checked)" />
        <span><strong>${esc(g.pasta_sugerida)}</strong> (${g.total})</span>
      </label>
    `;
  }).join('');

  const limite = 200;
  const fatia = sugestoes.slice(0, limite);
  const avisoCorte = sugestoes.length > limite
    ? `<tr><td colspan="6" class="muted" style="text-align:center;">Exibindo ${limite} de ${sugestoes.length} sugestões na prévia (todas as marcadas serão aplicadas).</td></tr>`
    : '';

  tbody.innerHTML = fatia.map(s => `
    <tr>
      <td style="text-align:center;">
        <input type="checkbox" ${_itensMarcados.has(s.estoque_item_id) ? 'checked' : ''}
          onchange="alternarItemClassificador(${s.estoque_item_id}, this.checked)" />
      </td>
      <td><code>${esc(codigoCurto(s.codigo))}</code></td>
      <td>${esc(s.nome)}</td>
      <td class="muted">${esc(s.raridade || '—')}</td>
      <td class="num">${s.preco_venda_centavos ? fmtBRL(s.preco_venda_centavos) : '—'}</td>
      <td><span class="badge b-blue">${esc(s.pasta_sugerida)}</span> <span class="muted" style="font-size:11px;">(${esc(s.regra_nome)})</span></td>
    </tr>
  `).join('') + avisoCorte;

  atualizarBotaoAplicar();
}

function obterJogoClassificadorAtual() {
  return document.getElementById('clf-jogo')?.value || 'YGO';
}

export async function aoMudarJogoClassificador(jogo) {
  const j = jogo === 'PKM' ? 'PKM' : 'YGO';
  const data = await api(`/api/estoque/classificador/regras?jogo=${encodeURIComponent(j)}`);
  _regrasAtuais = data.regras || [];
  _regrasPadrao = data.padrao || [];
  renderizarRegrasClassificador();
}

export async function abrirModalClassificador() {
  const { colecaoId, rotulo } = obterColecaoSelecionadaInfo();
  const escopoEl = document.getElementById('clf-escopo-texto');
  if (escopoEl) escopoEl.textContent = rotulo;

  let jogoInicial = document.getElementById('est-jogo')?.value || 'YGO';
  if (colecaoId) {
    const col = state.colecoesCache.find(c => c.id === colecaoId);
    if (col?.jogo) jogoInicial = col.jogo;
  }
  const selJogo = document.getElementById('clf-jogo');
  if (selJogo) selJogo.value = jogoInicial === 'PKM' ? 'PKM' : 'YGO';

  _simulacaoAtual = null;
  _itensMarcados.clear();
  renderizarRevisaoClassificador();

  await aoMudarJogoClassificador(jogoInicial);

  document.getElementById('modal-classificador').style.display = 'flex';
}

export function fecharModalClassificador() {
  document.getElementById('modal-classificador').style.display = 'none';
}

export async function salvarRegrasClassificador(btn) {
  await comBotaoCarregando(btn, async () => {
    const jogo = obterJogoClassificadorAtual();
    const regras = coletarRegrasDoModal();
    const res = await api('/api/estoque/classificador/regras', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ regras, jogo }),
    });
    _regrasAtuais = res.regras || regras;
    renderizarRegrasClassificador();
    toast(`Regras de pastas (${jogo}) salvas.`);
  });
}

export async function restaurarRegrasClassificador(btn) {
  if (!_regrasPadrao.length) return;
  await comBotaoCarregando(btn, async () => {
    const jogo = obterJogoClassificadorAtual();
    const res = await api('/api/estoque/classificador/regras', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ regras: _regrasPadrao, jogo }),
    });
    _regrasAtuais = res.regras || _regrasPadrao;
    renderizarRegrasClassificador();
    toast(`Regras padrão (${jogo}) restauradas.`);
  });
}

export async function simularClassificadorPastas(btn) {
  await comBotaoCarregando(btn, async () => {
    const { colecaoId } = obterColecaoSelecionadaInfo();
    const apenasSemPasta = document.getElementById('clf-sem-pasta')?.checked ?? true;
    const apenasEmEstoque = document.getElementById('clf-em-estoque')?.checked ?? true;
    const jogoFiltroEst = document.getElementById('est-jogo')?.value || '';
    const payload = {
      colecao_id: colecaoId,
      apenas_sem_pasta: apenasSemPasta,
      apenas_em_estoque: apenasEmEstoque,
    };
    if (!colecaoId && jogoFiltroEst) payload.jogo = jogoFiltroEst;
    const res = await api('/api/estoque/classificador/simular', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    _simulacaoAtual = res;
    _itensMarcados = new Set((res.sugestoes || []).map(s => s.estoque_item_id));
    renderizarRevisaoClassificador();
  });
}

export function alternarGrupoClassificador(regraId, pastaSugerida, checked) {
  if (!_simulacaoAtual) return;
  for (const s of _simulacaoAtual.sugestoes || []) {
    if (s.regra_id === regraId && s.pasta_sugerida === pastaSugerida) {
      if (checked) _itensMarcados.add(s.estoque_item_id);
      else _itensMarcados.delete(s.estoque_item_id);
    }
  }
  renderizarRevisaoClassificador();
}

export function alternarItemClassificador(estoqueItemId, checked) {
  if (checked) _itensMarcados.add(estoqueItemId);
  else _itensMarcados.delete(estoqueItemId);
  renderizarRevisaoClassificador();
}

export async function aplicarClassificadorPastas(btn) {
  if (!_simulacaoAtual || !_itensMarcados.size) return;
  const itens = (_simulacaoAtual.sugestoes || [])
    .filter(s => _itensMarcados.has(s.estoque_item_id))
    .map(s => ({ estoque_item_id: s.estoque_item_id, pasta: s.pasta_sugerida }));
  if (!itens.length) return;

  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/estoque/classificador/aplicar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ itens }),
    });
    fecharModalClassificador();
    await carregarItensColecao({ manterPagina: true, manterScroll: true });
    carregarPastas();
    atualizarBadgesGlobais();
    exibirFeedbackUndoLote(res);
    toast(`Pastas aplicadas em ${res.total_afetados} item(ns).`);
  });
}
