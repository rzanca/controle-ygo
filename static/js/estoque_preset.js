import { esc, fmtBRL, fmtNumInput, parseBRL } from './api.js';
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
let _painelAberto = false;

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

function formatarResumoPilula(p) {
  const qualCurta = String(p.qualidade || '').split(' - ')[0] || p.qualidade;
  const partes = [p.idioma, qualCurta, p.status];
  if (p.observacao && p.observacao.trim()) partes.push(`Pasta: ${p.observacao.trim()}`);
  if (p.sugerirMinMyp) partes.push(`Mín MYP (≥ ${fmtBRL(p.pisoCentavos || 50)})`);
  return partes.filter(Boolean).join(' · ');
}

export function renderizarPresetSessao() {
  const p = carregarPresetSessao();
  popularOpcoesPreset();

  const bar = document.getElementById('est-preset-bar');
  const btn = document.getElementById('preset-toggle-btn');
  const hint = document.getElementById('preset-hint');
  const pilula = document.getElementById('est-preset-pilula');
  const resumo = document.getElementById('est-preset-pilula-resumo');
  const editarBtn = document.getElementById('preset-editar-btn');
  const panel = document.getElementById('est-preset-panel');
  if (!bar || !btn || !panel) return;

  bar.classList.toggle('preset-bar-on', p.ativo);
  btn.className = p.ativo ? 'btn btn-amber btn-sm' : 'btn btn-ghost btn-sm';
  btn.textContent = p.ativo ? '⚡ Entrada Rápida (0 → N): ON' : '⚡ Entrada Rápida (0 → N): OFF';
  if (hint) hint.style.display = p.ativo ? 'none' : 'inline';
  if (pilula) pilula.style.display = p.ativo ? 'flex' : 'none';
  if (resumo) resumo.textContent = formatarResumoPilula(p);
  if (editarBtn) editarBtn.textContent = _painelAberto ? 'Recolher' : 'Editar';
  panel.style.display = p.ativo && _painelAberto ? 'block' : 'none';

  const obsEl = document.getElementById('preset-obs');
  if (obsEl && obsEl.value !== p.observacao) obsEl.value = p.observacao;
  const minEl = document.getElementById('preset-sugerir-min');
  if (minEl) minEl.checked = p.sugerirMinMyp;
  const pisoEl = document.getElementById('preset-piso');
  if (pisoEl && document.activeElement !== pisoEl) pisoEl.value = fmtNumInput(p.pisoCentavos);
}

export function alternarPresetSessao() {
  const p = { ...carregarPresetSessao() };
  p.ativo = !p.ativo;
  _painelAberto = p.ativo;
  salvarPresetSessao(p);
  renderizarPresetSessao();
}

export function alternarPainelPreset() {
  _painelAberto = !_painelAberto;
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
  const resumo = document.getElementById('est-preset-pilula-resumo');
  if (resumo) resumo.textContent = formatarResumoPilula(p);
}

export function limparPresetSessao() {
  const atual = carregarPresetSessao();
  salvarPresetSessao({ ...PRESET_PADRAO, ativo: atual.ativo });
  renderizarPresetSessao();
}

export function montarPayloadEntradaComPreset(item, novaQtd, payloadBase = {}) {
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
    out.preco_venda_centavos = Math.max(p.pisoCentavos || 50, item.min_preco_centavos);
  }
  return out;
}

export const aplicarPresetEmTransicao = montarPayloadEntradaComPreset;
