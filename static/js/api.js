export function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function codigoCurto(cod) {
  const s = String(cod || '').trim();
  if (/^pokemon[_\-\s]+/i.test(s)) {
    return s.replace(/^pokemon[_\-\s]+/i, '').replace(/_/g, ' ').toUpperCase();
  }
  return s.replace(/^yugioh[_\-\s]*/i, '').toUpperCase();
}

export function fmtBRL(c) {
  if (c === null || c === undefined) return '—';
  return (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export function fmtNumInput(c) {
  if (c === null || c === undefined) return '';
  return (c / 100).toFixed(2).replace('.', ',');
}

export function parseBRL(str) {
  if (!str) return 0;
  let s = String(str).replace(/[R$\s]/gi, '');
  if (s.includes(',') && s.includes('.')) s = s.replace(/\./g, '').replace(',', '.');
  else if (s.includes(',')) s = s.replace(',', '.');
  const n = Number(s);
  return Number.isFinite(n) ? Math.round(n * 100) : 0;
}

export function toast(msg, erro = false) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.background = erro ? '#7f1d1d' : '#064e3b';
  el.style.borderColor = erro ? '#dc2626' : '#059669';
  el.style.display = 'block';
  clearTimeout(el._t);
  el._t = setTimeout(() => { el.style.display = 'none'; }, 3800);
}

export async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  if (!res.ok) {
    let msg = `Erro HTTP ${res.status}`;
    try {
      const j = await res.json();
      msg = j.detail || msg;
    } catch {}
    toast(msg, true);
    throw new Error(msg);
  }
  return res.json();
}

export async function comBotaoCarregando(btn, fn) {
  if (!btn) return fn();
  if (btn.disabled) return;
  btn.disabled = true;
  try {
    return await fn();
  } finally {
    btn.disabled = false;
  }
}

export async function atualizarBadgesGlobais() {
  try {
    const r = await api('/api/resumo-badges');
    const bMyp = document.getElementById('nav-badge-myp');
    const bVendas = document.getElementById('nav-badge-vendas');
    if (bMyp) {
      bMyp.style.display = r.pendentes_myp > 0 ? 'inline-block' : 'none';
      bMyp.textContent = r.pendentes_myp;
    }
    if (bVendas) {
      bVendas.style.display = r.vendas_pendentes > 0 ? 'inline-block' : 'none';
      bVendas.textContent = r.vendas_pendentes;
    }
    const bRes = document.getElementById('sub-badge-reservas');
    if (bRes) {
      const ativas = r.reservas_ativas || 0;
      bRes.style.display = ativas > 0 ? 'inline-block' : 'none';
      bRes.textContent = ativas;
      bRes.className = `nav-badge ${(r.reservas_vencidas || 0) > 0 ? 'b-red' : 'b-amber'}`;
    }
    const bBridge = document.getElementById('nav-badge-bridge');
    if (bBridge) {
      const bPend = r.bridge_inbox_pendentes || 0;
      bBridge.style.display = bPend > 0 ? 'inline-block' : 'none';
      bBridge.textContent = bPend;
    }
  } catch {}
}

export async function carregarPastas() {
  try {
    const pastas = await api('/api/estoque/pastas');
    preencherDatalist('dl-pastas', pastas);
  } catch {}
}

export function preencherDatalist(id, arr) {
  const el = document.getElementById(id);
  if (el) el.innerHTML = arr.map(v => `<option value="${esc(v)}"></option>`).join('');
}
