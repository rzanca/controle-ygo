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
