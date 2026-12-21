import { api, atualizarBadgesGlobais, comBotaoCarregando, esc, fmtBRL, toast } from './api.js';
import { abrirPreviewYugipedia, renderizarDiffEstoque } from './importar.js';
import { abrirSubTabVenda } from './vendas.js';
import { aplicarPedidoMypResolvidoNaVenda } from './vendas_myp.js';

let _bridgeConfigCache = null;
let _bridgeColecoesYgo = [];

function _fmtTamanho(bytes) {
  if (!bytes) return '0 KB';
  return bytes >= 1048576
    ? `${(bytes / 1048576).toFixed(1)} MB`
    : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function _badgeTipoInbox(tipo) {
  if (tipo === 'PEDIDO_MYP') return '<span class="badge b-green">PEDIDO MYP</span>';
  if (tipo === 'YUGIPEDIA_PREVIEW') return '<span class="badge b-blue">YUGIPEDIA</span>';
  if (tipo === 'ESTOQUE_DIFF') return '<span class="badge b-amber">CONCILIAÇÃO</span>';
  return `<span class="badge">${esc(tipo)}</span>`;
}

function _resumoTextoInbox(it) {
  const r = it.resumo || {};
  if (it.tipo === 'PEDIDO_MYP') {
    const sub = r.subtotal_centavos ? ` · ${fmtBRL(r.subtotal_centavos)}` : '';
    return `${r.total_itens || 0} item(ns)${sub} · ${esc(r.status_pagamento || 'PENDENTE')}`;
  }
  if (it.tipo === 'YUGIPEDIA_PREVIEW') {
    if (r.pendente_vinculo) return `${r.total_cartas || 0} carta(s) aguardando vínculo com coleção YGO`;
    return `${r.ok || 0} OK · ${r.atencao || 0} Atenção · ${r.sem_match || 0} Sem Match`;
  }
  if (it.tipo === 'ESTOQUE_DIFF') {
    return `${r.divergentes || 0} divergente(s) de ${r.total || 0} registro(s)`;
  }
  return '';
}

function _renderBackupsPreBridge(lista) {
  const el = document.getElementById('bridge-backups-list');
  if (!el) return;
  if (!lista || !lista.length) {
    el.innerHTML = '<span class="muted">Nenhum snapshot pré-ponte gerado ainda.</span>';
    return;
  }
  el.innerHTML = lista
    .map(b => `<div class="row-between" style="font-size:11px;padding:2px 0;"><code>${esc(b.nome)}</code><span class="muted">${esc(b.modificado_em)} · ${_fmtTamanho(b.tamanho_bytes)}</span></div>`)
    .join('');
}

function _renderInboxBridge(itens) {
  const box = document.getElementById('bridge-inbox-list');
  if (!box) return;
  if (!itens || !itens.length) {
    box.innerHTML = '<div class="muted" style="padding:8px 0;">Nenhum item pendente recebido do navegador.</div>';
    return;
  }
  const optsYgo = _bridgeColecoesYgo
    .map(c => `<option value="${c.id}">${esc(c.nome_exibicao)}</option>`)
    .join('');

  box.innerHTML = itens
    .map(it => {
      let acaoHtml = '';
      if (it.tipo === 'PEDIDO_MYP') {
        acaoHtml = `<button type="button" class="btn btn-green btn-sm" onclick="abrirItemInboxBridge(${it.id}, this)">Abrir no PDV</button>`;
      } else if (it.tipo === 'YUGIPEDIA_PREVIEW') {
        if (it.colecao_id) {
          acaoHtml = `<button type="button" class="btn btn-sm" onclick="abrirItemInboxBridge(${it.id}, this)">Abrir Reconciliação</button>`;
        } else {
          acaoHtml = `
            <div class="row" style="gap:4px;">
              <select id="bridge-yugi-col-${it.id}" style="max-width:170px;">
                <option value="">Selecione coleção YGO...</option>
                ${optsYgo}
              </select>
              <button type="button" class="btn btn-sm" onclick="vincularEAbrirYugiInbox(${it.id}, this)">Vincular e Abrir</button>
            </div>`;
        }
      } else if (it.tipo === 'ESTOQUE_DIFF') {
        acaoHtml = `<button type="button" class="btn btn-amber btn-sm" onclick="abrirItemInboxBridge(${it.id}, this)">Abrir Conciliação</button>`;
      }
      return `
        <div class="card" style="margin:0 0 8px 0;padding:8px 10px;background:#0f172a;">
          <div class="row-between" style="gap:8px;flex-wrap:wrap;">
            <div>
              <div style="display:flex;align-items:center;gap:6px;margin-bottom:2px;">
                ${_badgeTipoInbox(it.tipo)}
                <strong>${esc(it.titulo)}</strong>
              </div>
              <div class="muted" style="font-size:11px;">${_resumoTextoInbox(it)} · ${esc(it.criado_em || '')}</div>
            </div>
            <div class="row" style="gap:6px;">
              ${acaoHtml}
              <button type="button" class="btn btn-ghost btn-sm" onclick="descartarInboxBridge(${it.id}, this)">Descartar</button>
            </div>
          </div>
        </div>`;
    })
    .join('');
}

function _renderColecoesJob(colecoes) {
  const el = document.getElementById('bridge-jobs-colecoes');
  if (!el) return;
  if (!colecoes || !colecoes.length) {
    el.innerHTML = '<div class="muted" style="font-size:12px;">Nenhuma coleção possui URL do MYP salva ainda. Sincronize ao menos uma coleção pelo userscript MYP v2.1.0.</div>';
    return;
  }
  el.innerHTML = colecoes
    .map(c => `
      <label class="row-between" style="padding:3px 0;font-size:12px;cursor:pointer;">
        <span><input type="checkbox" class="chk-bridge-job-col" value="${c.id}" checked /> <strong>${esc(c.nome_exibicao)}</strong> <span class="badge">${esc(c.jogo)}</span></span>
        <span class="muted" style="font-size:11px;">${esc(c.ultima_cotacao_em || 'sem cotação')}</span>
      </label>`)
    .join('');
}

function _renderJobAtivo(job) {
  const box = document.getElementById('bridge-job-ativo-box');
  if (!box) return;
  if (!job) {
    box.style.display = 'none';
    box.innerHTML = '';
    return;
  }
  const total = (job.itens || []).length;
  const idx = job.indice_atual || 0;
  const pausado = job.status === 'PAUSADO';
  box.style.display = 'block';
  box.innerHTML = `
    <div class="row-between" style="gap:8px;flex-wrap:wrap;">
      <div>
        <span class="badge ${pausado ? 'b-amber' : 'b-blue'}">${esc(job.status)}</span>
        <strong style="margin-left:4px;">${esc(job.tipo)}</strong>
        <span class="muted" style="margin-left:6px;">Progresso: ${idx}/${total}</span>
        <div class="muted" style="font-size:11px;margin-top:2px;">Abra o MYP no Firefox e clique em <strong>Executar Fila</strong> no painel do Violentmonkey.</div>
      </div>
      <div class="row" style="gap:6px;">
        <button type="button" class="btn btn-amber btn-sm" onclick="alternarPausaJobBridge(${job.id}, '${pausado ? 'ATIVO' : 'PAUSADO'}', this)">${pausado ? 'Retomar' : 'Pausar'}</button>
        <button type="button" class="btn btn-red btn-sm" onclick="abortarJobBridge(${job.id}, this)">Abortar</button>
      </div>
    </div>`;
}

export async function carregarPainelBridge() {
  const [cfg, inboxRes, colsYgo] = await Promise.all([
    api('/api/bridge/config?revelar=0'),
    api('/api/bridge/inbox?status=PENDENTE'),
    api('/api/colecoes?jogo=YGO'),
  ]);
  _bridgeConfigCache = cfg;
  _bridgeColecoesYgo = colsYgo || [];

  const chkAtivo = document.getElementById('bridge-ativo');
  const chkBkp = document.getElementById('bridge-backup-auto');
  const tokInp = document.getElementById('bridge-token-inp');
  if (chkAtivo) chkAtivo.checked = Boolean(cfg.ativo);
  if (chkBkp) chkBkp.checked = Boolean(cfg.backup_antes_mutacao);
  if (tokInp) tokInp.value = cfg.token_preview || '';

  _renderBackupsPreBridge(cfg.backups_pre_bridge || []);
  _renderInboxBridge(inboxRes.itens || []);
  _renderColecoesJob(cfg.colecoes_com_url || []);
  _renderJobAtivo(cfg.job_ativo || null);
}

export async function abrirModalBridge() {
  const modal = document.getElementById('modal-bridge');
  if (modal) modal.style.display = 'flex';
  await carregarPainelBridge();
}

export function fecharModalBridge() {
  const modal = document.getElementById('modal-bridge');
  if (modal) modal.style.display = 'none';
}

export async function salvarConfigBridge(btn) {
  await comBotaoCarregando(btn, async () => {
    await api('/api/bridge/config', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ativo: Boolean(document.getElementById('bridge-ativo')?.checked),
        backup_antes_mutacao: Boolean(document.getElementById('bridge-backup-auto')?.checked),
      }),
    });
    toast('Configurações da Ponte salvas.');
    await carregarPainelBridge();
  });
}

export async function mostrarCopiarTokenBridge(btn) {
  await comBotaoCarregando(btn, async () => {
    const cfg = await api('/api/bridge/config?revelar=1');
    const tok = cfg.token || '';
    const inp = document.getElementById('bridge-token-inp');
    if (inp) inp.value = tok;
    if (tok && navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(tok);
        toast('Token da Ponte exibido e copiado!');
        return;
      } catch (_) {}
    }
    toast('Token exibido. Copie manualmente do campo.');
  });
}

export async function rotacionarTokenBridge(btn) {
  if (!confirm('Rotacionar o token invalida imediatamente o token atual no Violentmonkey. Continuar?')) return;
  await comBotaoCarregando(btn, async () => {
    const cfg = await api('/api/bridge/config/rotacionar-token', { method: 'POST' });
    const inp = document.getElementById('bridge-token-inp');
    if (inp) inp.value = cfg.token || '';
    if (cfg.token && navigator.clipboard?.writeText) {
      try { await navigator.clipboard.writeText(cfg.token); } catch (_) {}
    }
    toast('Novo token gerado e copiado! Atualize no painel do Violentmonkey.');
  });
}

async function _consumirInboxEFechar(inboxId) {
  await api(`/api/bridge/inbox/${inboxId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: 'CONSUMIDO' }),
  });
  fecharModalBridge();
  atualizarBadgesGlobais();
}

export async function abrirItemInboxBridge(inboxId, btn) {
  await comBotaoCarregando(btn, async () => {
    const det = await api(`/api/bridge/inbox/${inboxId}`);
    if (det.tipo === 'PEDIDO_MYP') {
      const btnVendas = document.querySelector(".nav button[onclick*=\"'vendas'\"]");
      if (window.abrirTab) window.abrirTab('vendas', btnVendas);
      abrirSubTabVenda('nova', document.getElementById('vsubbtn-nova'));
      aplicarPedidoMypResolvidoNaVenda(det.payload || {});
      await _consumirInboxEFechar(inboxId);
    } else if (det.tipo === 'YUGIPEDIA_PREVIEW') {
      const btnImp = document.querySelector(".nav button[onclick*=\"'importar'\"]");
      if (window.abrirTab) window.abrirTab('importar', btnImp);
      abrirPreviewYugipedia(det.payload || {}, false);
      await _consumirInboxEFechar(inboxId);
    } else if (det.tipo === 'ESTOQUE_DIFF') {
      const btnImp = document.querySelector(".nav button[onclick*=\"'importar'\"]");
      if (window.abrirTab) window.abrirTab('importar', btnImp);
      renderizarDiffEstoque(det.payload || {});
      await _consumirInboxEFechar(inboxId);
    }
  });
}

export async function vincularEAbrirYugiInbox(inboxId, btn) {
  const sel = document.getElementById(`bridge-yugi-col-${inboxId}`);
  const colId = sel ? Number(sel.value) : 0;
  if (!colId) return toast('Selecione a coleção YGO destino.', true);
  await comBotaoCarregando(btn, async () => {
    const res = await api(`/api/bridge/inbox/${inboxId}/vincular-colecao`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ colecao_id: colId }),
    });
    const btnImp = document.querySelector(".nav button[onclick*=\"'importar'\"]");
    if (window.abrirTab) window.abrirTab('importar', btnImp);
    abrirPreviewYugipedia(res.preview || {}, false);
    await _consumirInboxEFechar(inboxId);
  });
}

export async function descartarInboxBridge(inboxId, btn) {
  await comBotaoCarregando(btn, async () => {
    await api(`/api/bridge/inbox/${inboxId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: 'DESCARTADO' }),
    });
    toast('Item descartado.');
    await carregarPainelBridge();
    atualizarBadgesGlobais();
  });
}

export async function criarJobBridge(tipo, btn) {
  const marcados = [...document.querySelectorAll('.chk-bridge-job-col:checked')].map(el => Number(el.value));
  if (!marcados.length) return toast('Selecione ao menos uma coleção com URL do MYP.', true);
  const mapa = new Map((_bridgeConfigCache?.colecoes_com_url || []).map(c => [Number(c.id), c]));
  const itens = marcados
    .map(id => mapa.get(id))
    .filter(Boolean)
    .map(c => ({
      colecao_id: c.id,
      nome_slug: c.nome_slug,
      nome_exibicao: c.nome_exibicao,
      jogo: c.jogo,
      myp_idedicao: c.myp_idedicao,
      myp_idmarca: c.myp_idmarca,
      url: c.myp_url,
    }));

  await comBotaoCarregando(btn, async () => {
    await api('/api/bridge/jobs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tipo, modo: 'FETCH_LEITURA', itens }),
    });
    toast(`Fila criada (${itens.length} coleção(ões)). Clique em Executar Fila no Violentmonkey.`);
    await carregarPainelBridge();
  });
}

export async function alternarPausaJobBridge(jobId, novoStatus, btn) {
  await comBotaoCarregando(btn, async () => {
    await api(`/api/bridge/jobs/${jobId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: novoStatus }),
    });
    await carregarPainelBridge();
  });
}

export async function abortarJobBridge(jobId, btn) {
  if (!confirm('Abortar a fila multi-coleção ativa?')) return;
  await comBotaoCarregando(btn, async () => {
    await api(`/api/bridge/jobs/${jobId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: 'ABORTADO' }),
    });
    toast('Fila abortada.');
    await carregarPainelBridge();
  });
}
