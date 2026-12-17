import { api, esc, fmtBRL } from './api.js';
import { abrirEstoqueComPreset } from './estoque_filtros.js';
import { renderizarGraficoCapitalSVG, renderizarGraficoMensalSVG } from './svg_charts.js';

const LS_GRAFICOS_KEY = 'ygo_dash_graficos_open';
let ultimoInsights = null;

function renderizarFilaAcao(alertas) {
  const el = document.getElementById('dash-fila-acao');
  if (!el || !alertas) return;

  const itens = [];
  if (alertas.radar_abaixo > 0) {
    itens.push({
      tipo: 'radar_abaixo',
      cls: 'dash-alert-critico',
      tag: 'CRÍTICO',
      texto: `${alertas.radar_abaixo} carta(s) <= -10% do Mín MYP`,
    });
  }
  if (alertas.reservas_vencidas > 0) {
    itens.push({
      tipo: 'reservas_vencidas',
      cls: 'dash-alert-critico',
      tag: 'CRÍTICO',
      texto: `${alertas.reservas_vencidas} reserva(s) vencida(s)`,
    });
  }
  if (alertas.sem_preco > 0) {
    itens.push({
      tipo: 'sem_preco',
      cls: 'dash-alert-atencao',
      tag: 'ATENÇÃO',
      texto: `${alertas.sem_preco} carta(s) sem preço`,
    });
  }
  if (alertas.sem_pasta > 0) {
    itens.push({
      tipo: 'sem_pasta',
      cls: 'dash-alert-atencao',
      tag: 'ATENÇÃO',
      texto: `${alertas.sem_pasta} carta(s) sem pasta`,
    });
  }
  const colAnt = alertas.colecoes_cotacao_antiga;
  if (colAnt && colAnt.total > 0) {
    const nomes = (colAnt.colecoes || []).slice(0, 3).map(c => c.nome_exibicao).join(', ');
    const extra = colAnt.total > 3 ? ` +${colAnt.total - 3}` : '';
    itens.push({
      tipo: 'colecoes_cotacao_antiga',
      cls: 'dash-alert-atencao',
      tag: 'ATENÇÃO',
      texto: `${colAnt.total} coleção(ões) com cotação antiga (${nomes}${extra})`,
    });
  }
  if (alertas.pendentes_myp > 0) {
    itens.push({
      tipo: 'pendentes_myp',
      cls: 'dash-alert-atencao',
      tag: 'ATENÇÃO',
      texto: `${alertas.pendentes_myp} pendente(s) MYP`,
    });
  }

  if (itens.length === 0) {
    el.innerHTML = '<div class="row-between"><strong style="font-size:13px;">Fila de Ação</strong><span class="text-green" style="font-size:12px;">Sem pendências operacionais ✓</span></div>';
    return;
  }

  const botoes = itens.map(it => `
    <button type="button" class="dash-alert-btn ${it.cls}" onclick="abrirDestinoAlertaDashboard('${it.tipo}')">
      <span>${it.tag}</span>
      <span>${esc(it.texto)}</span>
    </button>
  `).join('');

  el.innerHTML = `
    <div class="row-between" style="margin-bottom:8px;">
      <strong style="font-size:13px;">Fila de Ação</strong>
      <span class="muted" style="font-size:11px;">Clique para ir direto à pendência</span>
    </div>
    <div class="dash-fila-grid">${botoes}</div>
  `;
}

function renderizarSaudeEstoque(faixas, aging) {
  const el = document.getElementById('dash-saude-estoque');
  if (!el) return;

  const faixasRows = (faixas || []).map(f => `
    <tr>
      <td>${esc(f.label)}</td>
      <td class="num">${f.unidades}</td>
      <td class="num">${fmtBRL(f.valor_centavos)}</td>
      <td class="num">${Number(f.pct_capital || 0).toFixed(1)}%</td>
    </tr>
  `).join('');

  const agingRows = (aging || []).map(a => `
    <tr>
      <td>${esc(a.label)}</td>
      <td class="num">${a.skus}</td>
      <td class="num">${a.unidades}</td>
      <td class="num">${fmtBRL(a.valor_centavos)}</td>
    </tr>
  `).join('');

  el.innerHTML = `
    <div class="card" style="margin-bottom:0;">
      <h3 style="margin:0 0 8px 0;font-size:14px;">Concentração de Capital por Faixa</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Faixa</th><th class="num">Unidades</th><th class="num">Valor</th><th class="num">%</th></tr></thead>
          <tbody>${faixasRows}</tbody>
        </table>
      </div>
    </div>
    <div class="card" style="margin-bottom:0;">
      <h3 style="margin:0 0 8px 0;font-size:14px;">Envelhecimento (Aging — sem giro)</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Idade</th><th class="num">SKUs</th><th class="num">Unidades</th><th class="num">Valor</th></tr></thead>
          <tbody>${agingRows}</tbody>
        </table>
      </div>
    </div>
  `;
}

function renderizarGraficosSeAberto() {
  const det = document.getElementById('dash-graficos-opt');
  if (!det || !det.open || !ultimoInsights) return;
  const elMensal = document.getElementById('dash-svg-mensal');
  const elCapital = document.getElementById('dash-svg-capital');
  if (elMensal) elMensal.innerHTML = renderizarGraficoMensalSVG(ultimoInsights.serie_mensal);
  if (elCapital) elCapital.innerHTML = renderizarGraficoCapitalSVG(ultimoInsights.faixas_preco);
}

export function aoAlternarGraficosDashboard(open) {
  try {
    localStorage.setItem(LS_GRAFICOS_KEY, open ? '1' : '0');
  } catch { /* ignore */ }
  if (open) renderizarGraficosSeAberto();
}

export function abrirDestinoAlertaDashboard(tipo) {
  if (tipo === 'sem_preco') return abrirEstoqueComPreset('sem_preco', { forcarGlobal: true });
  if (tipo === 'sem_pasta') return abrirEstoqueComPreset('sem_pasta', { forcarGlobal: true });
  if (tipo === 'pendentes_myp') return abrirEstoqueComPreset('pendentes', { forcarGlobal: true });
  if (tipo === 'radar_abaixo') {
    if (window.abrirTab) window.abrirTab('estoque', document.querySelectorAll('.nav button')[1]);
    if (window.abrirSubTabEstoque) window.abrirSubTabEstoque('radar', document.getElementById('esubbtn-radar'));
    return;
  }
  if (tipo === 'reservas_vencidas') {
    if (window.abrirTab) window.abrirTab('vendas', document.querySelectorAll('.nav button')[3]);
    if (window.abrirSubTabVenda) window.abrirSubTabVenda('reservas', document.getElementById('subbtn-reservas'));
    return;
  }
  if (tipo === 'colecoes_cotacao_antiga') {
    if (window.abrirTab) window.abrirTab('importar', document.querySelectorAll('.nav button')[2]);
  }
}

export async function carregarDashboard(abrirTabFn) {
  const mes = document.getElementById('dash-mes').value;
  const jogo = document.getElementById('dash-jogo')?.value || '';
  const paramsDash = new URLSearchParams();
  if (mes) paramsDash.set('mes', mes);
  if (jogo) paramsDash.set('jogo', jogo);
  const qsDash = paramsDash.toString() ? `?${paramsDash.toString()}` : '';
  const qsInsights = jogo ? `?jogo=${encodeURIComponent(jogo)}` : '';
  const [d, insights] = await Promise.all([
    api('/api/dashboard' + qsDash),
    api('/api/dashboard/insights' + qsInsights),
  ]);
  ultimoInsights = insights;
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

  renderizarFilaAcao(insights?.alertas);
  renderizarSaudeEstoque(insights?.faixas_preco, insights?.aging);

  const det = document.getElementById('dash-graficos-opt');
  if (det) {
    let aberto = false;
    try {
      aberto = localStorage.getItem(LS_GRAFICOS_KEY) === '1';
    } catch { /* ignore */ }
    det.open = aberto;
    if (aberto) renderizarGraficosSeAberto();
  }
}

export function irParaSemPreco() {
  abrirEstoqueComPreset('sem_preco', { forcarGlobal: true });
}

function obterMesSelecionado() {
  return document.getElementById('dash-mes').value || new Date().toISOString().slice(0, 7);
}

export async function abrirRelatorioMensal() {
  const mes = obterMesSelecionado();
  const r = await api('/api/financeiro/relatorio-mensal?mes=' + encodeURIComponent(mes));
  document.getElementById('rel-mei-mes').textContent = r.mes;

  const resCompCls = r.resultado_competencia >= 0 ? 'text-green' : 'text-red';
  const resCaixaCls = r.resultado_caixa >= 0 ? 'text-green' : 'text-red';

  const despesasRows = r.despesas_por_categoria.map(c => `
    <tr>
      <td>${esc(c.categoria)}</td>
      <td class="num">${c.qtd}</td>
      <td class="num">${fmtBRL(c.total_centavos)}</td>
    </tr>
  `).join('') || '<tr><td colspan="3" class="muted">Nenhuma despesa operacional no mês.</td></tr>';

  document.getElementById('rel-mei-conteudo').innerHTML = `
    <div class="grid-kpi" style="margin-bottom:12px;">
      <div class="kpi">
        <div class="lbl">Receita Bruta MEI (Competência)</div>
        <div class="val">${fmtBRL(r.faturamento_bruto_total)}</div>
        <div class="sub">MYP: ${fmtBRL(r.faturamento_bruto_myp)} | Presencial: ${fmtBRL(r.faturamento_bruto_presencial)}</div>
      </div>
      <div class="kpi">
        <div class="lbl">Recebido em Caixa vs. A Receber</div>
        <div class="val text-green">${fmtBRL(r.recebido_liquido_caixa)}</div>
        <div class="sub">Bruto pago: ${fmtBRL(r.recebido_bruto_caixa)} | <span class="text-amber">A receber: ${fmtBRL(r.a_receber_pendente)} (${r.qtd_vendas_pendentes})</span></div>
      </div>
      <div class="kpi">
        <div class="lbl">Compras de Estoque + Despesas</div>
        <div class="val text-amber">${fmtBRL(r.total_compras_estoque + r.total_despesas_operacionais)}</div>
        <div class="sub">Compras: ${fmtBRL(r.total_compras_estoque)} | Despesas: ${fmtBRL(r.total_despesas_operacionais)}</div>
      </div>
      <div class="kpi">
        <div class="lbl">Resultado Final (Caixa vs. Competência)</div>
        <div class="val ${resCaixaCls}">${fmtBRL(r.resultado_caixa)}</div>
        <div class="sub">Competência: <span class="${resCompCls}">${fmtBRL(r.resultado_competencia)}</span> | ${r.qtd_vendas} venda(s) / ${r.qtd_cartas_vendidas} carta(s)</div>
      </div>
    </div>

    <div class="split-2">
      <div>
        <h4 style="margin:0 0 6px 0;font-size:13px;">Resumo Fiscal &amp; Operacional</h4>
        <div class="table-wrap">
          <table>
            <tbody>
              <tr><td>Faturamento Bruto Total (MEI)</td><td class="num"><strong>${fmtBRL(r.faturamento_bruto_total)}</strong></td></tr>
              <tr><td>Descontos Concedidos</td><td class="num">${fmtBRL(r.total_descontos)}</td></tr>
              <tr><td>Taxas MYP</td><td class="num">${fmtBRL(r.total_taxas_myp)}</td></tr>
              <tr><td>Saldo de Fretes / Embalagem</td><td class="num">${fmtBRL(r.saldo_fretes)}</td></tr>
              <tr><td>Receita Líquida de Vendas (Competência)</td><td class="num"><strong>${fmtBRL(r.receita_liquida_vendas)}</strong></td></tr>
              <tr><td>Compras de Estoque (Selados / Lotes / Avulsas)</td><td class="num">${fmtBRL(r.total_compras_estoque)}</td></tr>
              <tr><td>Despesas Operacionais</td><td class="num">${fmtBRL(r.total_despesas_operacionais)}</td></tr>
              <tr><td><strong>Resultado Competência</strong></td><td class="num ${resCompCls}"><strong>${fmtBRL(r.resultado_competencia)}</strong></td></tr>
              <tr><td><strong>Resultado Caixa (Efetivo)</strong></td><td class="num ${resCaixaCls}"><strong>${fmtBRL(r.resultado_caixa)}</strong></td></tr>
            </tbody>
          </table>
        </div>
      </div>
      <div>
        <h4 style="margin:0 0 6px 0;font-size:13px;">Despesas por Categoria</h4>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Categoria</th><th class="num">Qtd</th><th class="num">Total</th></tr></thead>
            <tbody>${despesasRows}</tbody>
          </table>
        </div>
      </div>
    </div>
  `;

  document.getElementById('dash-relatorio-mei').style.display = 'block';
}

export function fecharRelatorioMensal() {
  document.getElementById('dash-relatorio-mei').style.display = 'none';
}

export function exportarRelatorioMensalCSV() {
  const mes = obterMesSelecionado();
  window.location.href = '/api/financeiro/relatorio-mensal/csv?mes=' + encodeURIComponent(mes);
}
