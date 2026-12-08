import { api, codigoCurto, esc, fmtBRL } from './api.js';

let pickingAtual = null;
const STORAGE_KEY_FORMATO = 'ygo_picking_formato';

export async function abrirModalPicking(origem, id) {
  const url = origem === 'reserva' ? `/api/reservas/${id}/picking` : `/api/vendas/${id}/picking`;
  pickingAtual = await api(url);

  const fmtSalvo = localStorage.getItem(STORAGE_KEY_FORMATO) || 'a4';
  const selFmt = document.getElementById('picking-formato');
  if (selFmt) selFmt.value = fmtSalvo === '80mm' ? '80mm' : 'a4';

  const selModo = document.getElementById('picking-modo');
  if (selModo) selModo.value = 'separacao';

  renderizarPicking();
  document.getElementById('modal-picking').style.display = 'flex';
}

export function fecharModalPicking() {
  document.getElementById('modal-picking').style.display = 'none';
}

export function aoMudarFormatoPicking() {
  const fmt = document.getElementById('picking-formato')?.value || 'a4';
  localStorage.setItem(STORAGE_KEY_FORMATO, fmt);
  renderizarPicking();
}

function renderizarSeparacao(doc, is80) {
  const titulo = doc.tipo === 'RESERVA'
    ? `Separação — Reserva #${doc.id} (Válida até ${esc(doc.valido_ate)})`
    : `Separação — Venda #${doc.id} (${esc(doc.canal)})`;

  const grupos = new Map();
  for (const it of (doc.itens || [])) {
    const pasta = it.local_pasta || 'Sem pasta definida';
    if (!grupos.has(pasta)) grupos.set(pasta, []);
    grupos.get(pasta).push(it);
  }

  let corpo = '';
  for (const [pasta, itens] of grupos.entries()) {
    if (is80) {
      corpo += `<div class="picking-group-title">${esc(pasta)}</div>`;
      for (const it of itens) {
        corpo += `
          <div class="picking-item-80mm">
            <div>[ ] <strong>${it.quantidade}x</strong> ${esc(codigoCurto(it.codigo))} — <strong>${esc(it.nome)}</strong></div>
            <div style="color:#475569;padding-left:18px;">${esc([it.variante, it.colecao_nome].filter(Boolean).join(' • '))}</div>
          </div>
        `;
      }
    } else {
      corpo += `
        <div class="picking-group-title">${esc(pasta)} (${itens.reduce((s, x) => s + x.quantidade, 0)} un.)</div>
        <table style="width:100%;border-collapse:collapse;margin-bottom:8px;">
          <thead>
            <tr>
              <th style="width:28px;border-bottom:1px solid #cbd5e1;padding:4px;">[ ]</th>
              <th style="width:45px;border-bottom:1px solid #cbd5e1;padding:4px;">Qtd</th>
              <th style="border-bottom:1px solid #cbd5e1;padding:4px;">Código</th>
              <th style="border-bottom:1px solid #cbd5e1;padding:4px;">Carta / Variante</th>
              <th style="border-bottom:1px solid #cbd5e1;padding:4px;">Coleção</th>
            </tr>
          </thead>
          <tbody>
            ${itens.map(it => `
              <tr>
                <td style="border-bottom:1px solid #e2e8f0;padding:4px;text-align:center;">[ ]</td>
                <td style="border-bottom:1px solid #e2e8f0;padding:4px;"><strong>${it.quantidade}x</strong></td>
                <td style="border-bottom:1px solid #e2e8f0;padding:4px;"><code>${esc(codigoCurto(it.codigo))}</code></td>
                <td style="border-bottom:1px solid #e2e8f0;padding:4px;"><strong>${esc(it.nome)}</strong>${it.variante ? ` <span style="color:#475569;">(${esc(it.variante)})</span>` : ''}</td>
                <td style="border-bottom:1px solid #e2e8f0;padding:4px;">${esc(it.colecao_nome)}</td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      `;
    }
  }

  return `
    <div style="border-bottom:1px solid #cbd5e1;padding-bottom:6px;margin-bottom:8px;">
      <div style="font-weight:700;font-size:${is80 ? '12px' : '15px'};">${titulo}</div>
      <div>Data: ${esc(doc.data)} • Cliente: <strong>${esc(doc.cliente_nome)}</strong> • Total: <strong>${doc.totais?.qtd_cartas || 0} carta(s)</strong></div>
      ${doc.observacao ? `<div style="color:#475569;">Obs: ${esc(doc.observacao)}</div>` : ''}
    </div>
    ${corpo}
  `;
}

function renderizarComprovante(doc, is80) {
  const tituloDoc = doc.tipo === 'RESERVA'
    ? `Comprovante de Reserva #${doc.id}`
    : `Comprovante de Pedido #${doc.id}`;
  const tot = doc.totais || {};

  let listaHtml = '';
  if (is80) {
    listaHtml = (doc.itens || []).map(it => `
      <div class="picking-item-80mm">
        <div><strong>${it.quantidade}x</strong> ${esc(it.nome)}</div>
        <div style="display:flex;justify-content:space-between;color:#475569;">
          <span>${esc([codigoCurto(it.codigo), it.variante].filter(Boolean).join(' • '))}</span>
          <strong>${fmtBRL(it.subtotal_item_centavos)}</strong>
        </div>
      </div>
    `).join('');
  } else {
    listaHtml = `
      <table style="width:100%;border-collapse:collapse;margin-bottom:10px;">
        <thead>
          <tr>
            <th style="border-bottom:1px solid #cbd5e1;padding:4px;text-align:left;">Qtd</th>
            <th style="border-bottom:1px solid #cbd5e1;padding:4px;text-align:left;">Carta / Variante</th>
            <th style="border-bottom:1px solid #cbd5e1;padding:4px;text-align:right;">Unit.</th>
            <th style="border-bottom:1px solid #cbd5e1;padding:4px;text-align:right;">Subtotal</th>
          </tr>
        </thead>
        <tbody>
          ${(doc.itens || []).map(it => `
            <tr>
              <td style="border-bottom:1px solid #e2e8f0;padding:4px;">${it.quantidade}x</td>
              <td style="border-bottom:1px solid #e2e8f0;padding:4px;"><strong>${esc(it.nome)}</strong> <span style="color:#475569;">(${esc([codigoCurto(it.codigo), it.variante].filter(Boolean).join(' • '))})</span></td>
              <td style="border-bottom:1px solid #e2e8f0;padding:4px;text-align:right;">${fmtBRL(it.preco_unitario_centavos)}</td>
              <td style="border-bottom:1px solid #e2e8f0;padding:4px;text-align:right;"><strong>${fmtBRL(it.subtotal_item_centavos)}</strong></td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    `;
  }

  return `
    <div style="border-bottom:1px solid #cbd5e1;padding-bottom:6px;margin-bottom:8px;">
      <div style="font-weight:700;font-size:${is80 ? '13px' : '16px'};">RZancA TCG • Controle YGO</div>
      <div style="font-weight:600;">${tituloDoc}</div>
      <div>Data: ${esc(doc.data)}${doc.valido_ate ? ` • Válida até: <strong>${esc(doc.valido_ate)}</strong>` : ''}</div>
      <div>Cliente: <strong>${esc(doc.cliente_nome)}</strong></div>
    </div>
    ${listaHtml}
    <div style="border-top:1px solid #cbd5e1;padding-top:6px;margin-top:6px;text-align:right;">
      <div>Itens (${tot.qtd_cartas || 0}): <strong>${fmtBRL(tot.subtotal_centavos || 0)}</strong></div>
      ${(tot.desconto_centavos || 0) > 0 ? `<div>Desconto: -${fmtBRL(tot.desconto_centavos)}</div>` : ''}
      ${(tot.frete_recebido_centavos || 0) > 0 ? `<div>Frete: ${fmtBRL(tot.frete_recebido_centavos)}</div>` : ''}
      <div style="font-size:${is80 ? '13px' : '15px'};font-weight:700;margin-top:3px;">Total: ${fmtBRL(tot.total_cliente_centavos || 0)}</div>
    </div>
  `;
}

export function renderizarPicking() {
  if (!pickingAtual) return;
  const modo = document.getElementById('picking-modo')?.value || 'separacao';
  const fmt = document.getElementById('picking-formato')?.value || 'a4';
  const area = document.getElementById('picking-print-area');
  if (!area) return;

  const is80 = fmt === '80mm';
  area.className = `picking-preview ${is80 ? 'fmt-80mm' : 'fmt-a4'}`;
  area.innerHTML = modo === 'comprovante'
    ? renderizarComprovante(pickingAtual, is80)
    : renderizarSeparacao(pickingAtual, is80);
}

export function imprimirPicking() {
  const fmt = document.getElementById('picking-formato')?.value || 'a4';
  const limparClasses = () => {
    document.body.classList.remove('printing-picking', 'print-80mm', 'print-a4');
    window.removeEventListener('afterprint', limparClasses);
  };

  document.body.classList.add('printing-picking', fmt === '80mm' ? 'print-80mm' : 'print-a4');
  window.addEventListener('afterprint', limparClasses);
  setTimeout(limparClasses, 1500);
  window.print();
}
