// ==UserScript==
// @name         Yugipedia - Exportar Set Card List (CSV + Ponte Direta)
// @namespace    https://yugipedia.com/
// @version      2.0.0
// @description  Exporta código, nome e todas as raridades (com suporte a rowspan) do Yugipedia para CSV ou direto para a Ponte do Controle YGO.
// @match        *://yugipedia.com/wiki/Set_Card_Lists:*
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @connect      127.0.0.1
// @connect      localhost
// ==/UserScript==

(function () {
    'use strict';

    const DEFAULT_BRIDGE_URL = 'http://127.0.0.1:8000';

    function limparTexto(str) {
        return String(str || '').replace(/\s+/g, ' ').trim();
    }

    function sanitizarNome(str) {
        return String(str || 'yugipedia_set')
            .replace(/^Set Card Lists:\s*/i, '')
            .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
            .replace(/[^a-zA-Z0-9_-]+/g, '_')
            .replace(/^_+|_+$/g, '')
            .replace(/_+/g, '_') || 'yugipedia_set';
    }

    function escaparCSV(v) {
        const s = String(v ?? '');
        return /[;"\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    }

    function obterBridgeUrl() {
        return String(GM_getValue('ygo_bridge_url', DEFAULT_BRIDGE_URL) || DEFAULT_BRIDGE_URL).replace(/\/+$/, '');
    }

    function obterBridgeToken() {
        return String(GM_getValue('ygo_bridge_token', '') || '').trim();
    }

    function bridgeApi(method, path, payload = null) {
        const url = `${obterBridgeUrl()}${path}`;
        const token = obterBridgeToken();
        return new Promise((resolve, reject) => {
            if (!token) {
                reject(new Error('Token da ponte não configurado. Clique em ⚙ Ponte e cole o token do Controle YGO.'));
                return;
            }
            GM_xmlhttpRequest({
                method,
                url,
                timeout: 15000,
                headers: {
                    'Content-Type': 'application/json',
                    'X-YGO-Bridge-Token': token,
                },
                data: payload !== null ? JSON.stringify(payload) : undefined,
                onload: (resp) => {
                    let data = null;
                    try { data = JSON.parse(resp.responseText || '{}'); } catch (_) {}
                    if (resp.status >= 200 && resp.status < 300) {
                        resolve(data || {});
                        return;
                    }
                    if (resp.status === 401) {
                        reject(new Error('Token inválido — copie no botão Ponte do app.'));
                        return;
                    }
                    if (resp.status === 503) {
                        reject(new Error('Ponte pausada no app.'));
                        return;
                    }
                    reject(new Error((data && data.detail) || `Erro HTTP ${resp.status} na Ponte.`));
                },
                onerror: () => reject(new Error('Servidor local desligado? Verifique http://127.0.0.1:8000.')),
                ontimeout: () => reject(new Error('Tempo esgotado ao falar com o Controle YGO.')),
            });
        });
    }

    function extrairRaridadesCelula(td) {
        if (!td) return [];
        const clone = td.cloneNode(true);
        clone.querySelectorAll('br').forEach((br) => br.replaceWith('\n'));
        clone.querySelectorAll('li, p, div').forEach((el) => {
            el.insertAdjacentText('beforebegin', '\n');
        });
        return [...new Set(
            (clone.textContent || '')
                .split(/\n+/)
                .map((p) => limparTexto(p))
                .filter(Boolean)
        )];
    }

    function construirGradeTabela(tabela) {
        const trs = Array.from(tabela.querySelectorAll('tr'));
        const grid = [];

        trs.forEach((tr, rIdx) => {
            if (!grid[rIdx]) grid[rIdx] = [];
            let cIdx = 0;
            const cells = Array.from(tr.children).filter((el) => el.tagName === 'TD' || el.tagName === 'TH');

            for (const cell of cells) {
                while (grid[rIdx][cIdx] !== undefined) cIdx++;
                const rSpan = Math.max(1, parseInt(cell.getAttribute('rowspan') || '1', 10));
                const cSpan = Math.max(1, parseInt(cell.getAttribute('colspan') || '1', 10));
                const info = { el: cell, text: limparTexto(cell.textContent) };

                for (let dr = 0; dr < rSpan; dr++) {
                    if (!grid[rIdx + dr]) grid[rIdx + dr] = [];
                    for (let dc = 0; dc < cSpan; dc++) {
                        grid[rIdx + dr][cIdx + dc] = info;
                    }
                }
                cIdx += cSpan;
            }
        });

        return grid;
    }

    function coletarCartasYugipedia() {
        const tabelas = Array.from(document.querySelectorAll('table.wikitable, table.card-list'));
        const mapa = new Map();
        const ordem = [];

        for (const tabela of tabelas) {
            const grid = construirGradeTabela(tabela);
            if (grid.length < 2) continue;

            const headers = (grid[0] || []).map((c) => (c ? c.text.toLowerCase() : ''));
            const idxNum = headers.findIndex((h) => h.includes('card number') || h === 'number' || h === 'set number');
            const idxName = headers.findIndex((h) => h.includes('name'));
            const idxRarity = headers.findIndex((h) => h.includes('rarity') || h.includes('rarities'));

            if (idxNum < 0 || idxRarity < 0) continue;

            for (let r = 1; r < grid.length; r++) {
                const row = grid[r] || [];
                const cellNum = row[idxNum];
                const cellName = idxName >= 0 ? row[idxName] : null;
                const cellRar = row[idxRarity];

                if (!cellNum || !cellRar) continue;
                const codigo = cellNum.text;
                if (!codigo || !/[A-Z0-9]+-[A-Z0-9]+/i.test(codigo)) continue;

                const nome = cellName ? limparTexto(cellName.text.replace(/"/g, '')) : '';
                const rars = extrairRaridadesCelula(cellRar.el);
                if (!rars.length) continue;

                const chave = `${codigo.toUpperCase()}||${nome.toLowerCase()}`;
                if (!mapa.has(chave)) {
                    const entry = { codigo, nome, raridades: [] };
                    mapa.set(chave, entry);
                    ordem.push(entry);
                }
                const entry = mapa.get(chave);
                for (const rar of rars) {
                    if (!entry.raridades.includes(rar)) entry.raridades.push(rar);
                }
            }
        }

        const tituloEl = document.querySelector('#firstHeading, h1');
        const nomeSetRaw = tituloEl ? limparTexto(tituloEl.textContent) : document.title;
        return {
            nomeSetRaw,
            nomeSet: sanitizarNome(nomeSetRaw),
            cartas: ordem,
        };
    }

    function exportarYugipedia() {
        const { nomeSet, cartas } = coletarCartasYugipedia();
        if (!cartas.length) {
            alert('Nenhuma tabela de Set Card List encontrada nesta página.');
            return;
        }

        const hoje = new Date().toISOString().slice(0, 10);
        const linhas = ['yugipedia_card_number;name;rarities'];
        cartas.forEach((r) => {
            linhas.push([r.codigo, r.nome, r.raridades.join('|')].map(escaparCSV).join(';'));
        });

        const blob = new Blob(['\uFEFF' + linhas.join('\r\n')], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `yugipedia_${nomeSet}_${hoje}.csv`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        const multi = cartas.filter((x) => x.raridades.length > 1).length;
        const st = document.getElementById('yugipedia-export-status');
        if (st) st.textContent = `Exportadas ${cartas.length} cartas (${multi} c/ múltiplas raridades).`;
    }

    async function enviarYugipediaDireto(btn) {
        const st = document.getElementById('yugipedia-export-status');
        const { nomeSetRaw, cartas } = coletarCartasYugipedia();
        if (!cartas.length) {
            if (st) st.textContent = 'Nenhuma tabela de Set Card List encontrada.';
            return;
        }
        const selCol = document.getElementById('yugi-bridge-colecao');
        const colIdVal = selCol && selCol.value ? Number(selCol.value) : null;
        const registros = cartas.map((c) => ({
            yugipedia_card_number: c.codigo,
            name: c.nome,
            rarities: c.raridades.join('|'),
        }));

        if (btn) btn.disabled = true;
        if (st) st.textContent = `Enviando ${registros.length} carta(s) para o Controle YGO...`;
        try {
            const res = await bridgeApi('POST', '/api/bridge/yugipedia', {
                colecao_id: colIdVal,
                nome_set: nomeSetRaw.replace(/^Set Card Lists:\s*/i, ''),
                yugipedia_url: window.location.href,
                registros,
            });
            if (res.resolvido) {
                const r = res.resumo || {};
                if (st) st.textContent = `Enviado! ${r.ok || 0} OK, ${r.atencao || 0} Atenção — abra a Ponte no Controle YGO para confirmar.`;
            } else {
                if (st) st.textContent = `Enviado (${res.total_cartas} cartas)! Abra a Ponte no Controle YGO para vincular a coleção.`;
            }
        } catch (err) {
            if (st) st.textContent = err.message || 'Falha ao enviar para a Ponte.';
        } finally {
            if (btn) btn.disabled = false;
        }
    }

    async function carregarColecoesYgoBridge() {
        const sel = document.getElementById('yugi-bridge-colecao');
        if (!sel || !obterBridgeToken()) return;
        try {
            const res = await bridgeApi('GET', '/api/bridge/colecoes?jogo=YGO');
            const atual = sel.value;
            sel.innerHTML = '<option value="">Auto-detectar coleção</option>' +
                (res.colecoes || []).map((c) => `<option value="${c.id}">${c.nome_exibicao}</option>`).join('');
            if (atual) sel.value = atual;
        } catch (_) {}
    }

    function criarBotao() {
        if (document.getElementById('yugipedia-export-panel')) return;
        const box = document.createElement('div');
        box.id = 'yugipedia-export-panel';
        box.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:99999;background:#141a24;color:#f1f5f9;border:1px solid #334155;border-radius:10px;padding:10px 12px;box-shadow:0 8px 20px rgba(0,0,0,0.4);font-family:system-ui,sans-serif;font-size:12px;width:270px';
        box.innerHTML = `
            <div style="font-weight:700;margin-bottom:6px;display:flex;justify-content:space-between;align-items:center;">
                <span>Yugipedia -> Controle YGO</span>
                <span style="font-size:10px;color:#94a3b8;">v2.0.0 <button id="yugi-btn-cfg-ponte" type="button" style="background:none;border:none;color:#94a3b8;cursor:pointer;font-size:11px;padding:0 2px;">⚙</button></span>
            </div>
            <div id="yugi-cfg-ponte-box" style="display:none;background:#0f172a;border:1px solid #334155;border-radius:6px;padding:7px;margin-bottom:7px;">
                <input id="yugi-bridge-url" type="text" placeholder="http://127.0.0.1:8000" style="width:100%;box-sizing:border-box;margin-bottom:4px;padding:4px;font-size:10px;background:#1e293b;color:#f1f5f9;border:1px solid #475569;border-radius:4px;" />
                <input id="yugi-bridge-token" type="password" placeholder="Token da Ponte" style="width:100%;box-sizing:border-box;margin-bottom:4px;padding:4px;font-size:10px;background:#1e293b;color:#f1f5f9;border:1px solid #475569;border-radius:4px;" />
                <button id="yugi-bridge-testar" type="button" style="width:100%;padding:4px;background:#334155;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:10px;">Salvar e Testar</button>
                <div id="yugi-bridge-ping" style="font-size:10px;color:#94a3b8;margin-top:3px;"></div>
            </div>
            <select id="yugi-bridge-colecao" style="width:100%;margin-bottom:6px;padding:5px;background:#0f172a;color:#f1f5f9;border:1px solid #334155;border-radius:6px;font-size:11px;">
                <option value="">Auto-detectar coleção</option>
            </select>
            <button id="btn-send-yugipedia-bridge" type="button" style="width:100%;padding:7px;background:#059669;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;margin-bottom:5px;">
                ⚡ Enviar Raridades → App
            </button>
            <button id="btn-export-yugipedia" type="button" style="width:100%;padding:6px;background:#2563eb;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;">
                Exportar Raridades (CSV)
            </button>
            <div id="yugipedia-export-status" style="color:#94a3b8;font-size:11px;margin-top:6px;line-height:1.35;">Pronto para enviar.</div>
        `;
        document.body.appendChild(box);
        document.getElementById('yugi-bridge-url').value = obterBridgeUrl();
        document.getElementById('yugi-bridge-token').value = obterBridgeToken();

        document.getElementById('yugi-btn-cfg-ponte').addEventListener('click', () => {
            const cfgBox = document.getElementById('yugi-cfg-ponte-box');
            cfgBox.style.display = cfgBox.style.display === 'none' ? 'block' : 'none';
        });
        document.getElementById('yugi-bridge-testar').addEventListener('click', async () => {
            GM_setValue('ygo_bridge_url', document.getElementById('yugi-bridge-url').value.trim() || DEFAULT_BRIDGE_URL);
            GM_setValue('ygo_bridge_token', document.getElementById('yugi-bridge-token').value.trim());
            const pingEl = document.getElementById('yugi-bridge-ping');
            pingEl.textContent = 'Testando...';
            try {
                const res = await bridgeApi('GET', '/api/bridge/ping');
                pingEl.style.color = '#4ade80';
                pingEl.textContent = `● Conectado (v${res.versao_ponte}, ${res.total_colecoes} coleções)`;
                carregarColecoesYgoBridge();
            } catch (err) {
                pingEl.style.color = '#f87171';
                pingEl.textContent = `● ${err.message}`;
            }
        });
        document.getElementById('btn-send-yugipedia-bridge').addEventListener('click', (e) => enviarYugipediaDireto(e.currentTarget));
        document.getElementById('btn-export-yugipedia').addEventListener('click', exportarYugipedia);
        carregarColecoesYgoBridge();
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', criarBotao);
    else criarBotao();
})();
