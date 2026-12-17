import { api, comBotaoCarregando, esc, fmtBRL, toast } from './api.js';
import { abrirDetalheVenda, carregarVendas } from './vendas_historico.js';

export async function abrirModalMelhorEnvioConfig() {
  const cfg = await api('/api/envios/melhor-envio/config');
  document.getElementById('me-ambiente').value = cfg.ambiente || 'sandbox';
  document.getElementById('me-token').value = '';
  document.getElementById('me-token-status').textContent = cfg.token_configurado
    ? `Token salvo (${cfg.token_preview})`
    : 'Nenhum token salvo';

  const rem = cfg.remetente || {};
  document.getElementById('me-rem-nome').value = rem.nome || '';
  document.getElementById('me-rem-cpf').value = rem.cpf || '';
  document.getElementById('me-rem-tel').value = rem.telefone || '';
  document.getElementById('me-rem-email').value = rem.email || '';
  document.getElementById('me-rem-cep').value = rem.cep || '';
  document.getElementById('me-rem-uf').value = rem.uf || '';
  document.getElementById('me-rem-logradouro').value = rem.logradouro || '';
  document.getElementById('me-rem-numero').value = rem.numero || '';
  document.getElementById('me-rem-complemento').value = rem.complemento || '';
  document.getElementById('me-rem-bairro').value = rem.bairro || '';
  document.getElementById('me-rem-cidade').value = rem.cidade || '';

  const pac = cfg.pacote_padrao || {};
  document.getElementById('me-pac-alt').value = pac.altura_cm ?? 2;
  document.getElementById('me-pac-larg').value = pac.largura_cm ?? 12;
  document.getElementById('me-pac-comp').value = pac.comprimento_cm ?? 17;
  document.getElementById('me-pac-peso').value = pac.peso_kg ?? 0.10;
  document.getElementById('me-pac-seguro').checked = Boolean(pac.seguro_padrao);

  document.getElementById('modal-melhor-envio-config').style.display = 'flex';
}

export function fecharModalMelhorEnvioConfig() {
  document.getElementById('modal-melhor-envio-config').style.display = 'none';
}

export async function salvarConfigMelhorEnvio(btn) {
  await comBotaoCarregando(btn, async () => {
    const payload = {
      ambiente: document.getElementById('me-ambiente').value,
      token: document.getElementById('me-token').value.trim(),
      remetente: {
        nome: document.getElementById('me-rem-nome').value.trim(),
        cpf: document.getElementById('me-rem-cpf').value.trim(),
        telefone: document.getElementById('me-rem-tel').value.trim(),
        email: document.getElementById('me-rem-email').value.trim(),
        cep: document.getElementById('me-rem-cep').value.trim(),
        uf: document.getElementById('me-rem-uf').value.trim().toUpperCase(),
        logradouro: document.getElementById('me-rem-logradouro').value.trim(),
        numero: document.getElementById('me-rem-numero').value.trim(),
        complemento: document.getElementById('me-rem-complemento').value.trim(),
        bairro: document.getElementById('me-rem-bairro').value.trim(),
        cidade: document.getElementById('me-rem-cidade').value.trim(),
      },
      pacote_padrao: {
        altura_cm: parseInt(document.getElementById('me-pac-alt').value || '2', 10),
        largura_cm: parseInt(document.getElementById('me-pac-larg').value || '12', 10),
        comprimento_cm: parseInt(document.getElementById('me-pac-comp').value || '17', 10),
        peso_kg: parseFloat(document.getElementById('me-pac-peso').value || '0.10'),
        seguro_padrao: document.getElementById('me-pac-seguro').checked,
      },
    };
    await api('/api/envios/melhor-envio/config', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    fecharModalMelhorEnvioConfig();
    toast('Configuração do Melhor Envio salva.');
  });
}

export function renderizarBoxEnvioVenda(v) {
  const box = document.getElementById('vd-envio-box');
  if (!box) return;
  const meOrder = v.melhor_envio_order_id || '';
  const meStatus = v.melhor_envio_status || '';
  box.innerHTML = `
    <div style="background:var(--panel-2);padding:10px;border-radius:6px;border:1px solid var(--border);margin-bottom:12px;">
      <div class="row-between" style="margin-bottom:8px;">
        <strong style="font-size:12px;">Envio &amp; Rastreio</strong>
        ${meOrder ? `<span class="badge b-blue">ME #${esc(meOrder)} (${esc(meStatus || 'NO_CARRINHO')})</span>` : ''}
      </div>
      <div class="row" style="margin-bottom:8px;">
        <input type="text" id="vd-rastreio-inp" value="${esc(v.codigo_rastreio || '')}" placeholder="Código de rastreio (ex: Carta Registrada / Correios)" style="flex:1;" />
        <input type="text" id="vd-transp-inp" value="${esc(v.transportadora || '')}" placeholder="Transportadora" style="width:140px;" />
        <button type="button" class="btn btn-ghost btn-sm" onclick="salvarRastreioManualVenda(${v.id})">Salvar Rastreio</button>
      </div>
      <div class="row">
        <button type="button" class="btn btn-blue btn-sm" onclick="cotarMelhorEnvioVenda(${v.id}, this)">Cotar Melhor Envio</button>
        ${meOrder ? `<button type="button" class="btn btn-amber btn-sm" onclick="atualizarRastreioMelhorEnvio(${v.id}, this)">Atualizar Rastreio ME</button>` : ''}
      </div>
      <div id="vd-me-cotacoes" style="margin-top:8px;"></div>
    </div>
  `;
}

export async function salvarRastreioManualVenda(vendaId) {
  const cod = document.getElementById('vd-rastreio-inp')?.value.trim() || '';
  const transp = document.getElementById('vd-transp-inp')?.value.trim() || '';
  await api(`/api/envios/vendas/${vendaId}/rastreio`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ codigo_rastreio: cod, transportadora: transp }),
  });
  toast('Rastreio salvo.');
  await carregarVendas();
  abrirDetalheVenda(vendaId);
}

export async function cotarMelhorEnvioVenda(vendaId, btn) {
  const box = document.getElementById('vd-me-cotacoes');
  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/envios/melhor-envio/cotar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ venda_id: vendaId }),
    });
    const servicos = (res.servicos || []).filter(s => !s.erro && s.preco_centavos > 0);
    if (!servicos.length) {
      if (box) box.innerHTML = '<div class="muted" style="font-size:11px;">Nenhuma modalidade disponível para o CEP deste cliente.</div>';
      return;
    }
    if (box) {
      box.innerHTML = servicos.map(s => `
        <div class="row-between" style="padding:4px 0;border-top:1px solid var(--border);font-size:12px;">
          <span><strong>${esc(s.empresa)} ${esc(s.nome)}</strong> — ${s.prazo_dias ?? '?'} dia(s) · <strong>${fmtBRL(s.preco_centavos)}</strong></span>
          <button type="button" class="btn btn-green btn-sm" onclick="enviarCarrinhoMelhorEnvio(${vendaId}, ${s.id}, '${esc(`${s.empresa} ${s.nome}`.trim())}', this)">Enviar p/ Carrinho ME</button>
        </div>
      `).join('');
    }
  });
}

export async function enviarCarrinhoMelhorEnvio(vendaId, servicoId, transportadora, btn) {
  await comBotaoCarregando(btn, async () => {
    const res = await api('/api/envios/melhor-envio/carrinho', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ venda_id: vendaId, servico_id: servicoId, transportadora }),
    });
    toast(`Enviado ao carrinho Melhor Envio (#${res.melhor_envio_order_id}).`);
    await carregarVendas();
    abrirDetalheVenda(vendaId);
  });
}

export async function atualizarRastreioMelhorEnvio(vendaId, btn) {
  await comBotaoCarregando(btn, async () => {
    const res = await api(`/api/envios/vendas/${vendaId}/rastreio`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sincronizar_melhor_envio: true }),
    });
    toast(`Status ME: ${res.melhor_envio_status || 'atualizado'}${res.codigo_rastreio ? ` · Rastreio: ${res.codigo_rastreio}` : ''}`);
    await carregarVendas();
    abrirDetalheVenda(vendaId);
  });
}
