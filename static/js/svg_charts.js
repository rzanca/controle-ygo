import { esc, fmtBRL } from './api.js';

const CORES_FAIXAS = {
  alto: '#10b981',
  medio_alto: '#3b82f6',
  medio_baixo: '#8b5cf6',
  bulk: '#f59e0b',
  sem_preco: '#64748b',
};

function fmtMesCurto(mesIso) {
  const [ano, mes] = String(mesIso || '').split('-');
  if (!ano || !mes) return esc(mesIso || '');
  return `${mes}/${ano.slice(2)}`;
}

export function renderizarGraficoMensalSVG(serie) {
  if (!Array.isArray(serie) || serie.length === 0) {
    return '<div class="muted" style="font-size:12px;">Sem dados mensais para exibir.</div>';
  }

  const W = 640;
  const H = 200;
  const padL = 14;
  const padR = 14;
  const padT = 14;
  const padB = 28;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const maxVal = Math.max(
    1,
    ...serie.map(s => Math.max(s.faturamento_bruto_centavos || 0, s.saidas_centavos || 0)),
  );

  const grades = [0.25, 0.5, 0.75].map((f) => {
    const y = (padT + plotH * (1 - f)).toFixed(1);
    return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--border)" stroke-width="1" stroke-dasharray="3,3" />`;
  }).join('');

  const slotW = plotW / serie.length;
  const barW = Math.max(8, Math.min(26, (slotW - 14) / 2));
  const gap = 4;

  const barras = serie.map((s, idx) => {
    const cx = padL + slotW * idx + slotW / 2;
    const bruto = Math.max(0, s.faturamento_bruto_centavos || 0);
    const saidas = Math.max(0, s.saidas_centavos || 0);
    const hBruto = bruto > 0 ? Math.max(3, (bruto / maxVal) * plotH) : 0;
    const hSaidas = saidas > 0 ? Math.max(3, (saidas / maxVal) * plotH) : 0;
    const x1 = (cx - barW - gap / 2).toFixed(1);
    const x2 = (cx + gap / 2).toFixed(1);
    const y1 = (padT + plotH - hBruto).toFixed(1);
    const y2 = (padT + plotH - hSaidas).toFixed(1);
    const lbl = fmtMesCurto(s.mes);

    return `
      <rect x="${x1}" y="${y1}" width="${barW.toFixed(1)}" height="${hBruto.toFixed(1)}" rx="3" fill="#10b981">
        <title>${esc(s.mes)} — Faturamento Bruto: ${fmtBRL(bruto)}</title>
      </rect>
      <rect x="${x2}" y="${y2}" width="${barW.toFixed(1)}" height="${hSaidas.toFixed(1)}" rx="3" fill="#f59e0b">
        <title>${esc(s.mes)} — Saídas (Compras + Despesas): ${fmtBRL(saidas)}</title>
      </rect>
      <text x="${cx.toFixed(1)}" y="${H - 8}" text-anchor="middle" fill="var(--muted)" font-size="11">${lbl}</text>
    `;
  }).join('');

  return `
    <div class="dash-svg-legend">
      <span><i class="dash-svg-dot" style="background:#10b981;"></i>Faturamento Bruto</span>
      <span><i class="dash-svg-dot" style="background:#f59e0b;"></i>Saídas (Compras + Despesas)</span>
    </div>
    <svg class="dash-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Faturamento bruto vs saídas mensais">
      ${grades}
      <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}" stroke="var(--border)" stroke-width="1" />
      ${barras}
    </svg>
  `;
}

export function renderizarGraficoCapitalSVG(faixas) {
  if (!Array.isArray(faixas)) return '';
  const ativas = faixas.filter(f => (f.valor_centavos || 0) > 0 && f.chave !== 'sem_preco');
  const total = ativas.reduce((acc, f) => acc + (f.valor_centavos || 0), 0);
  if (total <= 0) {
    return '<div class="muted" style="font-size:12px;">Sem capital precificado em estoque para exibir.</div>';
  }

  const W = 640;
  const H = 36;
  const minW = 4;
  let larguras = ativas.map(f => Math.max(minW, (f.valor_centavos / total) * W));
  const somaLarguras = larguras.reduce((a, b) => a + b, 0);
  if (somaLarguras > 0) {
    const fator = W / somaLarguras;
    larguras = larguras.map(l => l * fator);
  }

  let xAtual = 0;
  const segs = ativas.map((f, idx) => {
    const w = idx === ativas.length - 1 ? Math.max(0, W - xAtual) : larguras[idx];
    const cor = CORES_FAIXAS[f.chave] || '#64748b';
    const rect = `
      <rect x="${xAtual.toFixed(1)}" y="4" width="${w.toFixed(1)}" height="28" fill="${cor}">
        <title>${esc(f.label)}: ${fmtBRL(f.valor_centavos)} (${Number(f.pct_capital || 0).toFixed(1)}%)</title>
      </rect>
    `;
    xAtual += w;
    return rect;
  }).join('');

  const legenda = ativas.map((f) => {
    const cor = CORES_FAIXAS[f.chave] || '#64748b';
    return `<span><i class="dash-svg-dot" style="background:${cor};"></i>${esc(f.label)}: <strong>${fmtBRL(f.valor_centavos)}</strong> (${Number(f.pct_capital || 0).toFixed(1)}%)</span>`;
  }).join('');

  return `
    <svg class="dash-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Distribuição de capital em estoque por faixa de preço">
      <clipPath id="dash-cap-clip"><rect x="0" y="4" width="${W}" height="28" rx="6" /></clipPath>
      <g clip-path="url(#dash-cap-clip)">${segs}</g>
    </svg>
    <div class="dash-svg-legend" style="margin-top:6px;">${legenda}</div>
  `;
}

export function renderizarGraficoComprasDespesasSVG(serie) {
  if (!Array.isArray(serie) || serie.length === 0) {
    return '<div class="muted" style="font-size:12px;">Sem dados mensais para exibir.</div>';
  }
  const W = 640;
  const H = 190;
  const padL = 14;
  const padR = 14;
  const padT = 14;
  const padB = 28;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const maxVal = Math.max(
    1,
    ...serie.map(s => Math.max(s.compras_centavos || 0, s.despesas_centavos || 0)),
  );
  const slotW = plotW / serie.length;
  const barW = Math.max(8, Math.min(26, (slotW - 14) / 2));
  const gap = 4;

  const barras = serie.map((s, idx) => {
    const cx = padL + slotW * idx + slotW / 2;
    const comp = Math.max(0, s.compras_centavos || 0);
    const desp = Math.max(0, s.despesas_centavos || 0);
    const hComp = comp > 0 ? Math.max(3, (comp / maxVal) * plotH) : 0;
    const hDesp = desp > 0 ? Math.max(3, (desp / maxVal) * plotH) : 0;
    const x1 = (cx - barW - gap / 2).toFixed(1);
    const x2 = (cx + gap / 2).toFixed(1);
    const y1 = (padT + plotH - hComp).toFixed(1);
    const y2 = (padT + plotH - hDesp).toFixed(1);
    const lbl = fmtMesCurto(s.mes);
    return `
      <rect x="${x1}" y="${y1}" width="${barW.toFixed(1)}" height="${hComp.toFixed(1)}" rx="3" fill="#3b82f6">
        <title>${esc(s.mes)} — Compras: ${fmtBRL(comp)}</title>
      </rect>
      <rect x="${x2}" y="${y2}" width="${barW.toFixed(1)}" height="${hDesp.toFixed(1)}" rx="3" fill="#f59e0b">
        <title>${esc(s.mes)} — Despesas: ${fmtBRL(desp)}</title>
      </rect>
      <text x="${cx.toFixed(1)}" y="${H - 8}" text-anchor="middle" fill="var(--muted)" font-size="11">${lbl}</text>
    `;
  }).join('');

  return `
    <div class="dash-svg-legend">
      <span><i class="dash-svg-dot" style="background:#3b82f6;"></i>Compras</span>
      <span><i class="dash-svg-dot" style="background:#f59e0b;"></i>Despesas</span>
    </div>
    <svg class="dash-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Compras vs despesas por mês">
      <line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}" stroke="var(--border)" stroke-width="1" />
      ${barras}
    </svg>
  `;
}

export function renderizarGraficoCategoriasSVG(categorias) {
  if (!Array.isArray(categorias) || categorias.length === 0) {
    return '<div class="muted" style="font-size:12px;">Nenhuma despesa registrada.</div>';
  }
  const total = categorias.reduce((acc, c) => acc + (c.total_centavos || 0), 0);
  if (total <= 0) return '<div class="muted" style="font-size:12px;">Sem valores para exibir.</div>';
  const cores = ['#f59e0b', '#3b82f6', '#10b981', '#8b5cf6', '#ec4899', '#64748b'];
  const W = 640;
  const rowH = 26;
  const H = categorias.length * rowH + 10;
  const maxVal = Math.max(1, ...categorias.map(c => c.total_centavos || 0));

  const linhas = categorias.map((c, idx) => {
    const y = idx * rowH + 4;
    const w = Math.max(4, ((c.total_centavos || 0) / maxVal) * 340);
    const cor = cores[idx % cores.length];
    const pct = ((c.total_centavos / total) * 100).toFixed(1);
    return `
      <text x="4" y="${y + 16}" fill="var(--text)" font-size="11">${esc(c.categoria)}</text>
      <rect x="140" y="${y + 4}" width="${w.toFixed(1)}" height="14" rx="3" fill="${cor}">
        <title>${esc(c.categoria)}: ${fmtBRL(c.total_centavos)} (${pct}%)</title>
      </rect>
      <text x="490" y="${y + 16}" fill="var(--muted)" font-size="11">${fmtBRL(c.total_centavos)} (${pct}%)</text>
    `;
  }).join('');

  return `<svg class="dash-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Despesas por categoria">${linhas}</svg>`;
}
