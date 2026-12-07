// ==UserScript==
// @name         MYP Cards - Cadastro Múltiplo Assistido
// @namespace    https://mypcards.com/
// @version      1.6
// @description  Exporta catálogo, opções e estoque; importa CSV com trava anti-sobrescrita, suporte a zerar estoque e geração de Log de Confirmação CSV para o Controle YGO.
// @match        *://*.mypcards.com/*
// @grant        none
// ==/UserScript==

(function () {
    'use strict';

    const DELAY_ENTRE_LINHAS_MS = 650;
    const TIMEOUT_SALVAMENTO_MS = 4000;
    let ultimoLogArquivo = null;

    function sleep(ms) { return new Promise((r) => setTimeout(r, ms)); }
    function limparTexto(el) { return el ? el.textContent.replace(/\s+/g, ' ').trim() : ''; }

    function obterDataLocal() {
        const d = new Date();
        return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    }

    function obterHoraLocal() {
        const d = new Date();
        return `${String(d.getHours()).padStart(2, '0')}${String(d.getMinutes()).padStart(2, '0')}${String(d.getSeconds()).padStart(2, '0')}`;
    }

    function sanitizarNomeArquivo(texto) {
        return String(texto || 'colecao_desconhecida')
            .replace(/[\\/]/g, ' ')
            .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
            .replace(/[^a-zA-Z0-9_-]+/g, '_')
            .replace(/^_+|_+$/g, '').replace(/_+/g, '_') || 'colecao_desconhecida';
    }

    function obterNomeColecao() {
        for (const span of document.querySelectorAll('.coluna-4 span')) {
            const t = limparTexto(span);
            if (/Edi[cç][aã]o\s*:/i.test(t)) {
                const b = span.querySelector('b');
                const bruto = b ? b.textContent : t.replace(/^.*?Edi[cç][aã]o\s*:\s*/i, '');
                const limpo = bruto.replace(/\s*\/\s*$/, '').trim();
                if (limpo) return sanitizarNomeArquivo(limpo);
            }
        }
        const m = document.body.innerText.match(/Edi[cç][aã]o:\s*([^\n/]+)/i);
        return m && m[1] ? sanitizarNomeArquivo(m[1].trim()) : 'colecao_desconhecida';
    }

    function escaparCSV(v) {
        const s = String(v ?? '');
        return /[;"\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    }

    function baixarArquivoCSV(nomeArquivo, linhasArray) {
        const blob = new Blob(['\uFEFF' + linhasArray.join('\r\n')], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url; a.download = nomeArquivo;
        document.body.appendChild(a); a.click(); document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    function parseNumero(str) {
        if (str === null || str === undefined) return NaN;
        let limpo = String(str).replace(/R\$/gi, '').replace(/\s+/g, '');
        if (limpo.includes(',') && limpo.includes('.')) limpo = limpo.replace(/\./g, '').replace(',', '.');
        else if (limpo.includes(',')) limpo = limpo.replace(',', '.');
        return Number(limpo);
    }

    function formatarPrecoParaCampo(valorStr, referenciaStr) {
        const num = parseNumero(valorStr);
        if (!Number.isFinite(num) || num <= 0) return null;
        const usaPonto = referenciaStr && /\d+\.\d{2}/.test(referenciaStr) && !/\d+,\d{2}/.test(referenciaStr);
        const fixo = num.toFixed(2);
        return usaPonto ? fixo : fixo.replace('.', ',');
    }

    function extrairOpcoesSelect(selectEl) {
        if (!selectEl) return [];
        return Array.from(selectEl.options)
            .filter((o) => !o.disabled && limparTexto(o) !== '')
            .map((o) => ({ value: o.value.trim(), texto: limparTexto(o) }));
    }

    function obterLinhasCarta() {
        const linhas = [];
        document.querySelectorAll('.detail-grid .row').forEach((row) => {
            const inputQtd = row.querySelector('input[name="Estoque[quantidadeestoque]"]');
            const inputPreco = row.querySelector('input[name="Estoque[precoestoque]"]');
            if (!inputQtd || !inputPreco) return;

            let container = row.parentElement;
            let infoBlock = null;
            for (let i = 0; i < 5 && container; i++) {
                infoBlock = container.querySelector('.cadastro-multiplo-linha-info');
                if (infoBlock) break;
                container = container.parentElement;
            }
            if (!infoBlock) return;

            const tituloEl = infoBlock.querySelector('.cadastro-multiplo-linha-info-titulo a') || infoBlock.querySelector('.cadastro-multiplo-linha-info-titulo');
            const codigoEl = infoBlock.querySelector('.cadastro-multiplo-linha-info-codigo');
            const estatisticas = infoBlock.querySelectorAll('.cadastro-multiplo-linha-info-estatistica .moeda');
            const qtdMercadoEl = infoBlock.querySelector('.cadastro-multiplo-linha-info-estatistica span[title="Quantidade a venda"]');

            const selIdioma = row.querySelector('select[name="Estoque[ididioma]"]');
            const selQualidade = row.querySelector('select[name="Estoque[qualidadeestoque]"]');
            const selRaridade = row.querySelector('select[name="Estoque[idfoil]"]');
            const selStatus = row.querySelector('select[name="Estoque[statusestoque]"]');

            linhas.push({
                idEstoque: (row.querySelector('input[name="Estoque[idestoque]"]')?.value || '').trim(),
                idProduto: (row.querySelector('input[name="Estoque[idproduto]"]')?.value || '').trim(),
                codigo: limparTexto(codigoEl),
                nome: limparTexto(tituloEl),
                qtdMercado: limparTexto(qtdMercadoEl),
                minPreco: estatisticas[0] ? limparTexto(estatisticas[0]) : '',
                medPreco: estatisticas[1] ? limparTexto(estatisticas[1]) : '',
                idiomaTexto: selIdioma ? limparTexto(selIdioma.selectedOptions[0]) : '',
                qualidadeTexto: selQualidade ? limparTexto(selQualidade.selectedOptions[0]) : '',
                raridadeTexto: selRaridade ? limparTexto(selRaridade.selectedOptions[0]) : '',
                statusTexto: selStatus ? limparTexto(selStatus.selectedOptions[0]) : '',
                qtdAtual: (inputQtd.value || '').trim(),
                precoAtual: (inputPreco.value || '').trim(),
                row, selIdioma, selQualidade, selRaridade, selStatus, inputQtd, inputPreco
            });
        });
        return linhas;
    }

    function exportarCSV() {
        const linhas = obterLinhasCarta();
        if (!linhas.length) return alert('Nenhuma linha de cadastro múltiplo encontrada nesta tela.');

        const colecao = obterNomeColecao();
        const dataStr = obterDataLocal();
        const p = linhas[0];
        const opIdiomas = extrairOpcoesSelect(p.selIdioma).map((o) => o.texto);
        const opQualidades = extrairOpcoesSelect(p.selQualidade).map((o) => o.texto);
        const opRaridades = extrairOpcoesSelect(p.selRaridade).map((o) => o.texto);
        const opStatus = extrairOpcoesSelect(p.selStatus).map((o) => o.texto);

        const csvLinhas = ['idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco'];
        linhas.forEach((item) => {
            csvLinhas.push([
                item.idProduto, item.codigo, item.nome, item.qtdMercado, item.minPreco, item.medPreco,
                item.idiomaTexto, item.qualidadeTexto, item.raridadeTexto, item.statusTexto, '', ''
            ].map(escaparCSV).join(';'));
        });

        const maxOp = Math.max(opIdiomas.length, opQualidades.length, opRaridades.length, opStatus.length);
        const csvOpcoes = ['idiomas;qualidades;raridades;status'];
        for (let i = 0; i < maxOp; i++) {
            csvOpcoes.push([opIdiomas[i] || '', opQualidades[i] || '', opRaridades[i] || '', opStatus[i] || ''].map(escaparCSV).join(';'));
        }

        baixarArquivoCSV(`mypcards_${colecao}_${dataStr}.csv`, csvLinhas);
        baixarArquivoCSV(`mypcards_${colecao}_opcoes_${dataStr}.csv`, csvOpcoes);
        atualizarStatus(`Exportadas ${linhas.length} cartas (${colecao}).`);
    }

    function exportarEstoqueCadastrado() {
        const linhas = obterLinhasCarta();
        const cadastradas = linhas.filter((item) => {
            const qtdNum = parseInt(item.qtdAtual.replace(/\D+/g, ''), 10);
            const precoNum = parseNumero(item.precoAtual);
            return Boolean(item.idEstoque) || (Number.isFinite(qtdNum) && qtdNum > 0) || (Number.isFinite(precoNum) && precoNum > 0);
        });
        if (!cadastradas.length) return alert('Nenhum item com estoque cadastrado encontrado nesta tela.');

        const colecao = obterNomeColecao();
        const dataStr = obterDataLocal();
        const csvEstoque = ['idestoque;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade_cadastrada;preco_cadastrado;min_preco_tela;med_preco_tela'];
        cadastradas.forEach((item) => {
            csvEstoque.push([
                item.idEstoque, item.idProduto, item.codigo, item.nome,
                item.idiomaTexto, item.qualidadeTexto, item.raridadeTexto, item.statusTexto,
                item.qtdAtual, item.precoAtual, item.minPreco, item.medPreco
            ].map(escaparCSV).join(';'));
        });

        baixarArquivoCSV(`mypcards_${colecao}_estoque_${dataStr}.csv`, csvEstoque);
        atualizarStatus(`Exportados ${cadastradas.length} itens cadastrados (${colecao}).`);
    }

    function parseCSV(texto) {
        const linhasBrutas = texto.replace(/^\uFEFF/, '').replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n').filter((l) => l.trim() !== '');
        if (linhasBrutas.length < 2) return [];
        const sep = linhasBrutas[0].includes(';') ? ';' : ',';
        const headers = linhasBrutas[0].split(sep).map((h) => h.replace(/^"|"$/g, '').trim().toLowerCase());
        const registros = [];

        for (let i = 1; i < linhasBrutas.length; i++) {
            const cols = [];
            let atual = '', aspas = false;
            const linha = linhasBrutas[i];
            for (let j = 0; j < linha.length; j++) {
                const ch = linha[j];
                if (ch === '"') {
                    if (aspas && linha[j + 1] === '"') { atual += '"'; j++; }
                    else aspas = !aspas;
                } else if (ch === sep && !aspas) {
                    cols.push(atual.trim()); atual = '';
                } else atual += ch;
            }
            cols.push(atual.trim());
            const obj = {};
            headers.forEach((h, idx) => { obj[h] = cols[idx] ?? ''; });
            registros.push(obj);
        }
        return registros;
    }

    function definirSelect(selectEl, valorDesejado) {
        if (!selectEl || !valorDesejado) return false;
        const alvo = String(valorDesejado).trim().toLowerCase();
        const opts = Array.from(selectEl.options).filter((o) => !o.disabled);
        const option =
            opts.find((o) => o.value.trim().toLowerCase() === alvo) ||
            opts.find((o) => o.textContent.trim().toLowerCase() === alvo) ||
            opts.find((o) => o.textContent.trim().toLowerCase().includes(alvo));
        if (!option) return false;
        if (selectEl.value !== option.value) {
            selectEl.value = option.value;
            selectEl.dispatchEvent(new Event('change', { bubbles: true }));
        }
        return true;
    }

    function preencherInput(inputEl, valor) {
        inputEl.focus();
        inputEl.value = valor;
        inputEl.dispatchEvent(new Event('input', { bubbles: true }));
        inputEl.dispatchEvent(new Event('change', { bubbles: true }));
        inputEl.dispatchEvent(new Event('blur', { bubbles: true }));
    }

    async function aguardarSalvamento(row) {
        const loadingEl = row.querySelector('.action-item .loading');
        const checkEl = row.querySelector('.action-item .check');
        const inicio = Date.now();
        await sleep(180);
        while (Date.now() - inicio < TIMEOUT_SALVAMENTO_MS) {
            const carregando = loadingEl && window.getComputedStyle(loadingEl).display !== 'none';
            const concluido = checkEl && window.getComputedStyle(checkEl).display !== 'none';
            if (!carregando && concluido) return true;
            if (!carregando && Date.now() - inicio > 750) return true;
            await sleep(120);
        }
        return false;
    }

    function linhaEstaOcupada(l) {
        const qtd = parseInt(String(l.qtdAtual || '').replace(/\D+/g, ''), 10);
        const preco = parseNumero(l.precoAtual);
        return Boolean(l.idEstoque) || (Number.isFinite(qtd) && qtd > 0) || (Number.isFinite(preco) && preco > 0);
    }

    function encontrarLinhaCorrespondente(linhasPagina, reg, usadasSet) {
        const idEst = (reg.idestoque || '').trim();
        const idProd = (reg.idproduto || '').trim();
        const cod = (reg.codigo || '').trim().toLowerCase();
        const idm = (reg.idioma || '').trim().toLowerCase();
        const qual = (reg.qualidade || '').trim().toLowerCase();
        const rar = (reg.raridade || '').trim().toLowerCase();

        const disponiveis = linhasPagina.filter((l) => !usadasSet.has(l));

        // 1) Se o CSV trouxe idestoque, só pode alterar exatamente aquele registro
        if (idEst) {
            const exata = disponiveis.find((l) => l.idEstoque === idEst);
            if (exata) return { linha: exata, bloqueio: null };
            return { linha: null, bloqueio: 'ID_ESTOQUE_NAO_ENCONTRADO' };
        }

        // 2) Sem idestoque: primeiro aceita match exato de variante (atualização segura da mesma carta)
        const daMesmaCarta = disponiveis.filter((l) =>
            (idProd && l.idProduto === idProd) || (!idProd && cod && l.codigo.toLowerCase() === cod)
        );

        if (!daMesmaCarta.length) {
            return { linha: null, bloqueio: null };
        }

        if (idm || qual || rar) {
            const varExata = daMesmaCarta.find((l) =>
                linhaEstaOcupada(l) &&
                (!idm || l.idiomaTexto.toLowerCase() === idm) &&
                (!qual || l.qualidadeTexto.toLowerCase() === qual) &&
                (!rar || l.raridadeTexto.toLowerCase() === rar)
            );
            if (varExata) return { linha: varExata, bloqueio: null };
        }

        // 3) Se for cadastro/variante nova, exige uma linha realmente vazia na tela
        const linhaLivre = daMesmaCarta.find((l) => !linhaEstaOcupada(l));
        if (linhaLivre) return { linha: linhaLivre, bloqueio: null };

        // 4) Bloqueia para nunca sobrescrever outra variante já cadastrada
        return { linha: null, bloqueio: 'BLOQUEADO_OUTRA_VARIANTE_NA_TELA' };
    }

    function montarLinhaLog(reg, idEstoqueFinal, resultado, detalhe) {
        return {
            item_id_local: reg.item_id_local || '',
            idestoque_final: idEstoqueFinal || reg.idestoque || '',
            idproduto: reg.idproduto || '',
            codigo: reg.codigo || '',
            nome: reg.nome || '',
            idioma: reg.idioma || '',
            qualidade: reg.qualidade || '',
            raridade: reg.raridade || '',
            status: reg.status || '',
            quantidade: reg.quantidade ?? reg.quantidade_cadastrada ?? '',
            preco: reg.preco ?? reg.preco_cadastrado ?? '',
            acao: reg.acao || '',
            sync_resultado: resultado,
            detalhe: detalhe || ''
        };
    }

    function gerarCSVLog(colecao, logRegistros) {
        const cabecalho = [
            'item_id_local', 'idestoque_final', 'idproduto', 'codigo', 'nome',
            'idioma', 'qualidade', 'raridade', 'status', 'quantidade', 'preco',
            'acao', 'sync_resultado', 'detalhe'
        ];
        const linhas = [cabecalho.join(';')];
        logRegistros.forEach((r) => {
            linhas.push(cabecalho.map((c) => escaparCSV(r[c])).join(';'));
        });
        const nomeArquivo = `log_sync_myp_${colecao}_${obterDataLocal()}_${obterHoraLocal()}.csv`;
        ultimoLogArquivo = { nomeArquivo, linhas };
        const btnLog = document.getElementById('btn-download-log-myp');
        if (btnLog) btnLog.style.display = 'block';
        baixarArquivoCSV(nomeArquivo, linhas);
    }

    async function processarArquivoCSV(file) {
        const registros = parseCSV(await file.text());
        if (!registros.length) return alert('Arquivo CSV vazio ou sem dados válidos.');

        const colecao = obterNomeColecao();
        const linhasPagina = obterLinhasCarta();
        const usadas = new Set();
        const plano = [];
        const logPre = [];
        const naoEncontrados = [];
        const variantesExtras = [];
        const alertasPreco = [];
        let totalUnidades = 0, totalRemocoes = 0, valorTotalEstimado = 0;

        for (const reg of registros) {
            const qtdStr = String(reg.quantidade ?? reg.quantidade_cadastrada ?? '').trim();
            if (qtdStr === '') {
                logPre.push(montarLinhaLog(reg, '', 'IGNORADA_SEM_QTD', 'Campo quantidade vazio'));
                continue;
            }
            const qtdNum = parseInt(qtdStr.replace(/\D+/g, ''), 10);
            if (!Number.isFinite(qtdNum) || qtdNum < 0) {
                logPre.push(montarLinhaLog(reg, '', 'IGNORADA_QTD_INVALIDA', 'Quantidade inválida'));
                continue;
            }

            const ehZerar = qtdNum === 0 || String(reg.acao || '').toUpperCase() === 'ZERAR';
            const match = encontrarLinhaCorrespondente(linhasPagina, reg, usadas);
            const linhaAlvo = match.linha;

            if (!linhaAlvo) {
                if (match.bloqueio === 'BLOQUEADO_OUTRA_VARIANTE_NA_TELA') {
                    const desc = `${reg.codigo} (${reg.idioma}/${reg.raridade})`;
                    variantesExtras.push(desc);
                    logPre.push(montarLinhaLog(
                        reg,
                        '',
                        'BLOQUEADO_OUTRA_VARIANTE_NA_TELA',
                        'Bloqueado p/ não sobrescrever outra variante já cadastrada: oculte o estoque cadastrado no MYP antes de subir'
                    ));
                } else if (match.bloqueio === 'ID_ESTOQUE_NAO_ENCONTRADO') {
                    naoEncontrados.push(reg.codigo || reg.idproduto || reg.nome);
                    logPre.push(montarLinhaLog(reg, '', 'ID_ESTOQUE_NAO_ENCONTRADO', 'idestoque não apareceu nesta tela (verifique filtros do MYP)'));
                } else {
                    const idProd = (reg.idproduto || '').trim();
                    const existeNaTela = idProd && linhasPagina.some((l) => l.idProduto === idProd);
                    if (existeNaTela) {
                        const desc = `${reg.codigo} (${reg.idioma}/${reg.raridade})`;
                        variantesExtras.push(desc);
                        logPre.push(montarLinhaLog(reg, '', 'NAO_ENCONTRADA_VARIANTE_EXTRA', '2ª variante da mesma carta: oculte estoque cadastrado e suba na próxima passada'));
                    } else {
                        naoEncontrados.push(reg.codigo || reg.idproduto || reg.nome);
                        logPre.push(montarLinhaLog(reg, '', 'NAO_ENCONTRADA', 'Carta não encontrada nesta tela do MYP'));
                    }
                }
                continue;
            }

            if (ehZerar) {
                const qtdTela = parseInt(linhaAlvo.qtdAtual.replace(/\D+/g, ''), 10);
                if (!linhaAlvo.idEstoque && (!Number.isFinite(qtdTela) || qtdTela <= 0)) {
                    logPre.push(montarLinhaLog(reg, '', 'IGNORADA_JA_ZERADA', 'Já estava zerada no MYP'));
                    continue;
                }
                usadas.add(linhaAlvo);
                totalRemocoes++;
                plano.push({ linhaAlvo, reg, qtdNum: 0, ehZerar: true, precoFormatado: null });
                continue;
            }

            const precoBruto = reg.preco ?? reg.preco_cadastrado;
            const precoNum = parseNumero(precoBruto);
            const precoFormatado = formatarPrecoParaCampo(precoBruto, linhaAlvo.minPreco || linhaAlvo.medPreco);
            if (!Number.isFinite(precoNum) || precoNum <= 0 || !precoFormatado) {
                logPre.push(montarLinhaLog(reg, '', 'IGNORADA_SEM_PRECO', 'Preço vazio ou inválido'));
                continue;
            }

            const refMed = parseNumero(linhaAlvo.medPreco);
            if (Number.isFinite(refMed) && refMed > 0 && (precoNum > refMed * 3 || precoNum < refMed * 0.25)) {
                alertasPreco.push(`${linhaAlvo.codigo}: R$ ${precoNum.toFixed(2)} (média: ${linhaAlvo.medPreco})`);
            }

            usadas.add(linhaAlvo);
            totalUnidades += qtdNum;
            valorTotalEstimado += qtdNum * precoNum;
            plano.push({ linhaAlvo, reg, qtdNum, ehZerar: false, precoFormatado });
        }

        if (!plano.length) {
            gerarCSVLog(colecao, logPre);
            return alert(`Nenhuma ação pronta para envio.\nVariantes extras / bloqueadas: ${variantesExtras.length}\nNão encontradas: ${naoEncontrados.length}`);
        }

        const resumo = [
            `Atualizações/Cadastros: ${plano.length - totalRemocoes} (${totalUnidades} unidades)`,
            `Remoções (Qtd = 0): ${totalRemocoes}`,
            `Valor estimado dos cadastros: R$ ${valorTotalEstimado.toFixed(2).replace('.', ',')}`,
            variantesExtras.length ? `Variantes extras / bloqueadas p/ 2ª passada (${variantesExtras.length}): ${variantesExtras.slice(0, 5).join(', ')}` : '',
            naoEncontrados.length ? `Não encontradas na tela: ${naoEncontrados.length}` : '',
            alertasPreco.length ? `\nAtenção - preços fora da média:\n- ${alertasPreco.slice(0, 8).join('\n- ')}` : '',
            `\nExecutar preenchimento agora? (Um CSV de log será baixado ao final)`
        ].filter(Boolean).join('\n');

        if (!confirm(resumo)) return atualizarStatus('Envio cancelado.');

        let sucesso = 0, falhas = 0;
        const logFinal = [...logPre];

        for (let i = 0; i < plano.length; i++) {
            const { linhaAlvo, reg, qtdNum, ehZerar, precoFormatado } = plano[i];
            atualizarStatus(`${i + 1}/${plano.length}: ${ehZerar ? 'Zerando' : 'Enviando'} ${linhaAlvo.codigo}...`);
            linhaAlvo.row.scrollIntoView({ behavior: 'smooth', block: 'center' });

            const alertasSelect = [];
            if (ehZerar) {
                preencherInput(linhaAlvo.inputQtd, '0');
            } else {
                if (reg.idioma && !definirSelect(linhaAlvo.selIdioma, reg.idioma)) alertasSelect.push(`idioma:${reg.idioma}`);
                if (reg.qualidade && !definirSelect(linhaAlvo.selQualidade, reg.qualidade)) alertasSelect.push(`qual:${reg.qualidade}`);
                if (reg.raridade && !definirSelect(linhaAlvo.selRaridade, reg.raridade)) alertasSelect.push(`rar:${reg.raridade}`);
                if (reg.status && !definirSelect(linhaAlvo.selStatus, reg.status)) alertasSelect.push(`status:${reg.status}`);
                await sleep(140);
                preencherInput(linhaAlvo.inputQtd, String(qtdNum));
                await sleep(120);
                preencherInput(linhaAlvo.inputPreco, precoFormatado);
            }

            const ok = await aguardarSalvamento(linhaAlvo.row);
            const idEstDepois = (linhaAlvo.row.querySelector('input[name="Estoque[idestoque]"]')?.value || '').trim();

            if (ok) {
                sucesso++;
                linhaAlvo.row.style.outline = ehZerar ? '2px solid #f59e0b' : '2px solid #2ecc71';
                logFinal.push(montarLinhaLog(
                    reg,
                    idEstDepois,
                    'OK',
                    alertasSelect.length ? `Salvo c/ aviso de select (${alertasSelect.join(', ')})` : (ehZerar ? 'Zerado no MYP' : 'Salvo no MYP')
                ));
            } else {
                falhas++;
                linhaAlvo.row.style.outline = '2px solid #e74c3c';
                logFinal.push(montarLinhaLog(reg, idEstDepois, 'FALHA_SALVAMENTO', 'Timeout aguardando confirmação do MYP'));
            }
            await sleep(DELAY_ENTRE_LINHAS_MS);
        }

        gerarCSVLog(colecao, logFinal);

        const pendentesLista = logFinal.filter((l) => l.sync_resultado !== 'OK' && l.sync_resultado !== 'IGNORADA_JA_ZERADA');
        const logBox = document.getElementById('log-myp-assist');
        if (logBox) {
            if (pendentesLista.length) {
                logBox.style.display = 'block';
                logBox.innerHTML = `<strong style="color:#fbbf24;">Não enviadas (${pendentesLista.length}):</strong><br/>` +
                    pendentesLista.map((p) => `• ${p.codigo} (${p.idioma}/${p.raridade}) — ${p.sync_resultado}`).join('<br/>');
            } else {
                logBox.style.display = 'none';
                logBox.innerHTML = '';
            }
        }

        atualizarStatus(`Concluído: ${sucesso} ok, ${falhas} falhas, ${variantesExtras.length} var. extra(s). Log CSV baixado.`);
        alert([
            `Processo finalizado e Log de Confirmação baixado!`,
            `Sucesso: ${sucesso}`,
            `Falhas de salvamento: ${falhas}`,
            `Variantes extras / bloqueadas (subir em 2ª passada): ${variantesExtras.length}`,
            `Não encontradas: ${naoEncontrados.length}`,
            `\nImporte o arquivo "log_sync_myp_..." no Controle YGO para confirmar só o que subiu.`
        ].join('\n'));
    }

    let statusEl;
    function atualizarStatus(msg) { if (statusEl) statusEl.textContent = msg; }

    function criarPainel() {
        if (document.getElementById('myp-assist-panel')) return;
        const painel = document.createElement('div');
        painel.id = 'myp-assist-panel';
        painel.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:99999;background:#141a24;color:#f1f5f9;border:1px solid #334155;border-radius:10px;padding:12px 14px;box-shadow:0 10px 25px rgba(0,0,0,0.45);font-family:system-ui,-apple-system,sans-serif;font-size:12px;width:300px';
        painel.innerHTML = `
            <div style="font-weight:700;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;">
                <span>MYP Cadastro Assistido</span><span style="font-size:10px;color:#94a3b8;">v1.6</span>
            </div>
            <div style="display:flex;gap:6px;margin-bottom:6px;">
                <button id="btn-export-myp" type="button" style="flex:1;padding:6px;background:#2563eb;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;">Exportar CSV</button>
                <button id="btn-export-estoque-myp" type="button" style="flex:1;padding:6px;background:#7c3aed;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;">Exportar Estoque</button>
            </div>
            <div style="margin-bottom:6px;">
                <button id="btn-import-myp" type="button" style="width:100%;padding:7px 8px;background:#059669;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;">Importar CSV e Preencher</button>
            </div>
            <button id="btn-download-log-myp" type="button" style="display:none;width:100%;margin-bottom:6px;padding:6px;background:#d97706;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;">Baixar Último Log (CSV)</button>
            <input id="input-file-myp" type="file" accept=".csv,text/csv" style="display:none;" />
            <div id="status-myp-assist" style="color:#cbd5e1;font-size:11px;line-height:1.35;">Pronto na tela.</div>
            <div id="log-myp-assist" style="display:none;margin-top:6px;max-height:110px;overflow:auto;background:#0f172a;border:1px solid #334155;border-radius:6px;padding:6px;font-size:10px;line-height:1.4;"></div>
        `;
        document.body.appendChild(painel);
        statusEl = document.getElementById('status-myp-assist');

        const fileInput = document.getElementById('input-file-myp');
        document.getElementById('btn-export-myp').addEventListener('click', exportarCSV);
        document.getElementById('btn-export-estoque-myp').addEventListener('click', exportarEstoqueCadastrado);
        document.getElementById('btn-import-myp').addEventListener('click', () => fileInput.click());
        document.getElementById('btn-download-log-myp').addEventListener('click', () => {
            if (ultimoLogArquivo) baixarArquivoCSV(ultimoLogArquivo.nomeArquivo, ultimoLogArquivo.linhas);
        });
        fileInput.addEventListener('change', (e) => {
            if (e.target.files?.[0]) processarArquivoCSV(e.target.files[0]).finally(() => { fileInput.value = ''; });
        });
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', criarPainel);
    else criarPainel();
})();