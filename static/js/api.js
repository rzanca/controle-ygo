export function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function codigoCurto(cod) {
  return String(cod || '').replace(/^yugioh[_\-\s]*/i, '').toUpperCase();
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
