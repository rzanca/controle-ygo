import { api, esc, fmtBRL } from './api.js';

export async function carregarDashboard(abrirTabFn) {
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

export function irParaSemPreco() {
  document.getElementById('flt-sem-preco').checked = true;
  document.getElementById('flt-com-estoque').checked = true;
  window.abrirTab('estoque', document.querySelectorAll('.nav button')[1]);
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
