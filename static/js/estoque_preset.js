import { esc, fmtNumInput, parseBRL } from './api.js';
import { obterListaOpcoes } from './state.js';

const STORAGE_KEY = 'ygo_preset_sessao_v1';

const PRESET_PADRAO = {
  ativo: false,
  idioma: 'PT',
  qualidade: 'NM - Quase nova',
  status: 'Vender',
  observacao: '',
  sugerirMinMyp: false,
  pisoCentavos: 50,
};

let _presetCache = null;

export function carregarPresetSessao() {
  if (_presetCache) return _presetCache;
  let salvo = {};
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (raw) salvo = JSON.parse(raw) || {};
  } catch {
    salvo = {};
  }
  const piso = Number(salvo.pisoCentavos);
  _presetCache = {
    ativo: Boolean(salvo.ativo),
    idioma: typeof salvo.idioma === 'string' && salvo.idioma ? salvo.idioma : PRESET_PADRAO.idioma,
    qualidade: typeof salvo.qualidade === 'string' && salvo.qualidade ? salvo.qualidade : PRESET_PADRAO.qualidade,
    status: typeof salvo.status === 'string' && salvo.status ? salvo.status : PRESET_PADRAO.status,
    observacao: typeof salvo.observacao === 'string' ? salvo.observacao : '',
    sugerirMinMyp: Boolean(salvo.sugerirMinMyp),
    pisoCentavos: Number.isFinite(piso) && piso >= 0 ? Math.round(piso) : PRESET_PADRAO.pisoCentavos,
  };
  return _presetCache;
}

function salvarPresetSessao(preset) {
  _presetCache = preset;
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(preset));
  } catch {
    // sessionStorage indisponivel em modo restrito
  }
}

function preencherSelectPreset(elId, chaveOpcoes, valorAtual) {
  const el = document.getElementById(elId);
  if (!el) return;
  const lista = obterListaOpcoes(chaveOpcoes, valorAtual);
  const alvo = String(valorAtual || '').trim().toLowerCase();
  el.innerHTML = lista.map(op =>
    `<option value="${esc(op)}" ${op.toLowerCase() === alvo ? 'selected' : ''}>${esc(op)}</option>`
  ).join('');
}

export function popularOpcoesPreset() {
  const p = carregarPresetSessao();
  preencherSelectPreset('preset-idioma', 'idiomas', p.idioma);
  preencherSelectPreset('preset-qualidade', 'qualidades', p.qualidade);
  preencherSelectPreset('preset-status', 'status', p.status);
}

export function renderizarPresetSessao() {
  const p = carregarPresetSessao();
  popularOpcoesPreset();

  const bar = document.getElementById('est-preset-bar');
  const btn = document.getElementById('preset-toggle-btn');
  const hint = document.getElementById('preset-hint');
  const campos = document.getElementById('est-preset-campos');
  if (!bar || !btn || !campos) return;

  bar.classList.toggle('preset-bar-on', p.ativo);
  btn.className = p.ativo ? 'btn btn-amber btn-sm' : 'btn btn-ghost btn-sm';
  btn.textContent = p.ativo ? '⚡ Entrada Rápida (0 → N): ON' : '⚡ Entrada Rápida (0 → N): OFF';
  if (hint) hint.style.display = p.ativo ? 'none' : 'inline';
  campos.style.display = p.ativo ? 'flex' : 'none';

  const obsEl = document.getElementById('preset-obs');
  if (obsEl && obsEl.value !== p.observacao) obsEl.value = p.observacao;

  const minEl = document.getElementById('preset-sugerir-min');
  if (minEl) minEl.checked = p.sugerirMinMyp;

  const pisoEl = document.getElementById('preset-piso');
  if (pisoEl) {
    const pisoFmt = fmtNumInput(p.pisoCentavos);
    if (document.activeElement !== pisoEl) pisoEl.value = pisoFmt;
  }
}

export function alternarPresetSessao() {
  const p = { ...carregarPresetSessao() };
  p.ativo = !p.ativo;
  salvarPresetSessao(p);
  renderizarPresetSessao();
}

export function atualizarCampoPreset() {
  const p = { ...carregarPresetSessao() };
  const idiomaEl = document.getElementById('preset-idioma');
  const qualEl = document.getElementById('preset-qualidade');
  const statusEl = document.getElementById('preset-status');
  const obsEl = document.getElementById('preset-obs');
  const minEl = document.getElementById('preset-sugerir-min');
  const pisoEl = document.getElementById('preset-piso');

  if (idiomaEl && idiomaEl.value) p.idioma = idiomaEl.value;
  if (qualEl && qualEl.value) p.qualidade = qualEl.value;
  if (statusEl && statusEl.value) p.status = statusEl.value;
  if (obsEl) p.observacao = obsEl.value;
  if (minEl) p.sugerirMinMyp = minEl.checked;
  if (pisoEl) p.pisoCentavos = Math.max(0, parseBRL(pisoEl.value));

  salvarPresetSessao(p);
}

export function limparPresetSessao() {
  const atual = carregarPresetSessao();
  salvarPresetSessao({ ...PRESET_PADRAO, ativo: atual.ativo });
  renderizarPresetSessao();
}

export function aplicarPresetEmTransicao(item, novaQtd, payloadBase = {}) {
  const p = carregarPresetSessao();
  if (!p.ativo || !item) return payloadBase;
  if ((item.quantidade || 0) !== 0 || !(novaQtd > 0)) return payloadBase;

  const out = { ...payloadBase };
  if (p.idioma) out.idioma = p.idioma;
  if (p.qualidade) out.qualidade = p.qualidade;
  if (p.status) out.status = p.status;

  const obsLimpa = String(p.observacao || '').trim();
  if (obsLimpa) out.observacao = obsLimpa;

  if (
    p.sugerirMinMyp &&
    (!item.preco_venda_centavos || item.preco_venda_centavos <= 0) &&
    (item.min_preco_centavos || 0) > 0
  ) {
    const piso = Math.max(0, Number(p.pisoCentavos) || 0);
    out.preco_venda_centavos = Math.max(piso, item.min_preco_centavos);
  }
  return out;
}
