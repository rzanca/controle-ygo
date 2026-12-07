// ==UserScript==
// @name         Yugipedia - Exportar Set Card List (CSV)
// @namespace    https://yugipedia.com/
// @version      1.1
// @description  Exporta código, nome (incluindo variantes como extended art) e todas as raridades (com suporte a rowspan) do Yugipedia.
// @match        *://yugipedia.com/wiki/Set_Card_Lists:*
// @grant        none
// ==/UserScript==

(function () {
    'use strict';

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

    function exportarYugipedia() {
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

        if (!ordem.length) {
            alert('Nenhuma tabela de Set Card List encontrada nesta página.');
            return;
        }

        const tituloEl = document.querySelector('#firstHeading, h1');
        const nomeSet = sanitizarNome(tituloEl ? tituloEl.textContent : document.title);
        const hoje = new Date().toISOString().slice(0, 10);

        const linhas = ['yugipedia_card_number;name;rarities'];
        ordem.forEach((r) => {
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

        const multi = ordem.filter((x) => x.raridades.length > 1).length;
        const st = document.getElementById('yugipedia-export-status');
        if (st) st.textContent = `Exportadas ${ordem.length} cartas (${multi} c/ múltiplas raridades).`;
    }

    function criarBotao() {
        if (document.getElementById('yugipedia-export-panel')) return;
        const box = document.createElement('div');
        box.id = 'yugipedia-export-panel';
        box.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:99999;background:#141a24;color:#f1f5f9;border:1px solid #334155;border-radius:10px;padding:10px 12px;box-shadow:0 8px 20px rgba(0,0,0,0.4);font-family:system-ui,sans-serif;font-size:12px;width:240px';
        box.innerHTML = `
            <div style="font-weight:700;margin-bottom:6px;display:flex;justify-content:space-between;">
                <span>Yugipedia -> Controle YGO</span><span style="font-size:10px;color:#94a3b8;">v1.1</span>
            </div>
            <button id="btn-export-yugipedia" type="button" style="width:100%;padding:7px;background:#2563eb;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;">
                Exportar Raridades (CSV)
            </button>
            <div id="yugipedia-export-status" style="color:#94a3b8;font-size:11px;margin-top:6px;">Pronto para exportar.</div>
        `;
        document.body.appendChild(box);
        document.getElementById('btn-export-yugipedia').addEventListener('click', exportarYugipedia);
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', criarBotao);
    else criarBotao();
})();