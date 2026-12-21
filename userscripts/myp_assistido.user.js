// ==UserScript==
// @name         MYP Cards - Cadastro Múltiplo Assistido
// @namespace    https://mypcards.com/
// @version      2.0.2
// @description  Exporta catálogo, opções, estoque e livro de ofertas; importa CSV com trava anti-sobrescrita, fila assistida de cotação, Log de Confirmação CSV e exportação de Pedido de Venda (JSON) para o Controle YGO.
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

    function detectarJogoTelaMyp() {
        if (/[?&]idmarca=2(?:&|$)/i.test(window.location.search || '')) return 'PKM';
        if (document.querySelector('a[href*="/pokemon/produto/"]')) return 'PKM';
        const codEl = document.querySelector('.cadastro-multiplo-linha-info-codigo, .carrinho-item-codigo');
        if (codEl && /^pokemon_/i.test(limparTexto(codEl))) return 'PKM';
        return 'YGO';
    }

    function montarObjetoLinha(row) {
        const inputQtd = row.querySelector('input[name="Estoque[quantidadeestoque]"]');
        const inputPreco = row.querySelector('input[name="Estoque[precoestoque]"]');
        if (!inputQtd || !inputPreco) return null;

        let container = row.parentElement;
        let infoBlock = null;
        for (let i = 0; i < 5 && container; i++) {
            infoBlock = container.querySelector('.cadastro-multiplo-linha-info');
            if (infoBlock) break;
            container = container.parentElement;
        }
        if (!infoBlock) return null;

        const tituloEl = infoBlock.querySelector('.cadastro-multiplo-linha-info-titulo a') || infoBlock.querySelector('.cadastro-multiplo-linha-info-titulo');
        const codigoEl = infoBlock.querySelector('.cadastro-multiplo-linha-info-codigo');
        const estatisticas = infoBlock.querySelectorAll('.cadastro-multiplo-linha-info-estatistica .moeda');
        const qtdMercadoEl = infoBlock.querySelector('.cadastro-multiplo-linha-info-estatistica span[title="Quantidade a venda"]');

        const selIdioma = row.querySelector('select[name="Estoque[ididioma]"]');
        const selQualidade = row.querySelector('select[name="Estoque[qualidadeestoque]"]');
        const selRaridade = row.querySelector('select[name="Estoque[idraridade]"], select[name="Estoque[idfoil]"]');
        const selStatus = row.querySelector('select[name="Estoque[statusestoque]"]');

        return {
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
            btnAdd: row.querySelector('a.add-estoque'),
            row, selIdioma, selQualidade, selRaridade, selStatus, inputQtd, inputPreco
        };
    }

    function obterLinhasCarta() {
        const linhas = [];
        document.querySelectorAll('.detail-grid .row').forEach((row) => {
            const obj = montarObjetoLinha(row);
            if (obj) linhas.push(obj);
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

    function normalizarChaveSelect(str) {
        return String(str || '')
            .replace(/[\u2018\u2019']/g, ' ')
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '')
            .replace(/['’`´\-_/]+/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
    }

    const GRUPOS_ALIASES_RARIDADE_MYP = [
        ['comum', 'common', 'short print', 'super short print'],
        ['rara', 'rare'],
        ['uncommon'],
        ['super rara', 'super rare'],
        ['ultra rara', 'ultra rare'],
        ['secreta rara', 'rara secreta', 'secret rare'],
        ['prismatic secret rare', 'secreta prismatica', 'rara secreta prismatica'],
        ['quarter century secret rare', 'quarter century', 'qcsr'],
        ['platinum secret rare', 'platinum secret rares', 'secreta platina'],
        ['platinum rare'],
        ['ultimate rare', 'ultimate rara'],
        ['prismatic ultimate rare', 'prismatic style ultimate rare'],
        ["collector's rare", 'collectors rare', 'collector s rare', 'rara de colecionador'],
        ["prismatic collector's rare", 'prismatic collectors rare', 'prismatic collector s rare', 'prismatic style collector s rares', "prismatic style collector's rares"],
        ['starlight rare'],
        ['ghost rare', 'rara fantasma'],
        ['gold rare', 'rara dourada'],
        ['premium gold rare'],
        ['gold secret rare', 'gold secret'],
        ['mosaic rare'],
        ['shatterfoil rare', 'shatterfoil'],
        ['starfoil rare'],
        ['parallel rare', 'paralela', 'normal parallel rare'],
        ['super parallel rare'],
        ['ultra parallel rare', 'parallel ultra rare'],
        ["secret pharaoh's rare", 'secret pharaoh s rare'],
        ["ultra pharaoh's rare", 'ultra pharaoh s rare'],
        ['emblazoned secret rare'],
        ['emblazoned ultra rare'],
        ['grand master rare', 'grao mestre', 'rara grao mestre'],
    ];

    const ALIASES_RARIDADE_MYP = (() => {
        const mapa = {};
        for (const grupo of GRUPOS_ALIASES_RARIDADE_MYP) {
            const normGrupo = Array.from(new Set(grupo.map(normalizarChaveSelect).filter(Boolean)));
            for (const chave of normGrupo) {
                mapa[chave] = normGrupo;
            }
        }
        return mapa;
    })();

    function raridadeEquivalente(a, b) {
        const na = normalizarChaveSelect(a);
        const nb = normalizarChaveSelect(b);
        if (!na || !nb) return false;
        if (na === nb) return true;
        const grupo = ALIASES_RARIDADE_MYP[na];
        return Boolean(grupo && grupo.includes(nb));
    }

    function resolverOpcaoSelect(selectEl, valorDesejado, { estrito = false, mapaAliases = null } = {}) {
        if (!selectEl || !valorDesejado) return null;
        const alvo = normalizarChaveSelect(valorDesejado);
        if (!alvo) return null;
        const opts = Array.from(selectEl.options).filter((o) => !o.disabled);

        const porValue = opts.find((o) => normalizarChaveSelect(o.value) === alvo);
        if (porValue) return porValue;

        const porTexto = opts.find((o) => normalizarChaveSelect(o.textContent) === alvo);
        if (porTexto) return porTexto;

        if (mapaAliases) {
            const grupo = mapaAliases[alvo];
            if (grupo && grupo.length) {
                const aliasSet = new Set(grupo.map(normalizarChaveSelect));
                const porAlias = opts.find((o) =>
                    aliasSet.has(normalizarChaveSelect(o.textContent)) ||
                    aliasSet.has(normalizarChaveSelect(o.value))
                );
                if (porAlias) return porAlias;
            }
        }

        if (!estrito) {
            return opts.find((o) => normalizarChaveSelect(o.textContent).includes(alvo)) || null;
        }
        return null;
    }

    function definirSelect(selectEl, valorDesejado, opts = {}) {
        const option = resolverOpcaoSelect(selectEl, valorDesejado, opts);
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

    function lerErroValidacaoLinha(row) {
        if (!row) return '';
        const msgs = [];
        row.querySelectorAll('.help-block').forEach((hb) => {
            const estilo = window.getComputedStyle(hb);
            if (estilo.display === 'none' || estilo.visibility === 'hidden') return;
            const txt = limparTexto(hb);
            if (txt) msgs.push(txt);
        });
        if (msgs.length) return msgs.join(' | ');
        if (row.classList.contains('has-error') || row.classList.contains('is-invalid') || row.querySelector('.has-error, .is-invalid')) {
            return 'Erro de validação no MYP';
        }
        return '';
    }

    async function aguardarSalvamento(row, { ehZerar = false } = {}) {
        const loadingEl = row.querySelector('.action-item .loading');
        const checkEl = row.querySelector('.action-item .check');
        const inicio = Date.now();
        await sleep(180);
        while (Date.now() - inicio < TIMEOUT_SALVAMENTO_MS) {
            const msgErro = lerErroValidacaoLinha(row);
            if (msgErro) {
                return {
                    ok: false,
                    codigoErro: /j[aá]\s+possui.*cadastrada/i.test(msgErro) ? 'ERRO_DUPLICADA_MYP' : 'ERRO_VALIDACAO_MYP',
                    detalhe: msgErro,
                };
            }
            const carregando = loadingEl && window.getComputedStyle(loadingEl).display !== 'none';
            const concluido = checkEl && window.getComputedStyle(checkEl).display !== 'none';
            if (!carregando && concluido) {
                await sleep(150);
                const msgPos = lerErroValidacaoLinha(row);
                if (msgPos) {
                    return {
                        ok: false,
                        codigoErro: /j[aá]\s+possui.*cadastrada/i.test(msgPos) ? 'ERRO_DUPLICADA_MYP' : 'ERRO_VALIDACAO_MYP',
                        detalhe: msgPos,
                    };
                }
                return { ok: true, codigoErro: '', detalhe: '' };
            }
            const idEstAtual = (row.querySelector('input[name="Estoque[idestoque]"]')?.value || '').trim();
            if (!carregando && Date.now() - inicio > 1400 && (ehZerar || idEstAtual)) {
                return { ok: true, codigoErro: '', detalhe: '' };
            }
            await sleep(120);
        }
        const msgFinal = lerErroValidacaoLinha(row);
        if (msgFinal) {
            return {
                ok: false,
                codigoErro: /j[aá]\s+possui.*cadastrada/i.test(msgFinal) ? 'ERRO_DUPLICADA_MYP' : 'ERRO_VALIDACAO_MYP',
                detalhe: msgFinal,
            };
        }
        return { ok: false, codigoErro: 'FALHA_SALVAMENTO', detalhe: 'Timeout aguardando confirmação do MYP' };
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
        const acaoReg = String(reg.acao || '').trim().toUpperCase();
        const precoReg = parseNumero(reg.preco ?? reg.preco_cadastrado);
        const temPrecoReg = Number.isFinite(precoReg) && precoReg > 0;

        const disponiveis = linhasPagina.filter((l) => !usadasSet.has(l));

        // 1) Se o CSV trouxe idestoque, só pode alterar exatamente aquele registro
        if (idEst) {
            const exata = disponiveis.find((l) => l.idEstoque === idEst);
            if (exata) return { linha: exata, bloqueio: null };
            return { linha: null, bloqueio: 'ID_ESTOQUE_NAO_ENCONTRADO' };
        }

        // 2) Sem idestoque: busca todas as linhas da mesma carta na página e as disponíveis
        const todasDaMesmaCarta = linhasPagina.filter((l) =>
            (idProd && l.idProduto === idProd) || (!idProd && cod && l.codigo.toLowerCase() === cod)
        );
        if (!todasDaMesmaCarta.length) {
            return { linha: null, bloqueio: null };
        }

        const daMesmaCarta = disponiveis.filter((l) =>
            (idProd && l.idProduto === idProd) || (!idProd && cod && l.codigo.toLowerCase() === cod)
        );

        // Quando acao === 'CRIAR', nunca editar linha ocupada (pula o Passo 2)
        if (acaoReg !== 'CRIAR' && (idm || qual || rar)) {
            const varExata = daMesmaCarta.find((l) => {
                if (!linhaEstaOcupada(l)) return false;
                if (idm && l.idiomaTexto.toLowerCase() !== idm) return false;
                if (qual && l.qualidadeTexto.toLowerCase() !== qual) return false;
                if (rar && !raridadeEquivalente(l.raridadeTexto, rar)) return false;
                if (!temPrecoReg) return false;
                const precoLinha = parseNumero(l.precoAtual);
                if (!Number.isFinite(precoLinha) || precoLinha <= 0) return false;
                if (Math.abs(precoLinha - precoReg) > 0.001) return false;
                return true;
            });
            if (varExata) return { linha: varExata, bloqueio: null };
        }

        // 3) Se for cadastro/variante nova ou preço diferente, exige linha vazia na tela
        const linhaLivre = daMesmaCarta.find((l) => !linhaEstaOcupada(l));
        if (linhaLivre) return { linha: linhaLivre, bloqueio: null };

        // 4) Se a carta tem botão "+ Adicionar estoque" na tela, cria linha nova na mesma passada
        const linhaRef = todasDaMesmaCarta.find((l) => l.btnAdd);
        if (linhaRef) {
            return { linha: null, bloqueio: 'CRIAR_VIA_BOTAO_ADD', linhaRef };
        }

        // 5) Bloqueia para nunca sobrescrever outra variante já cadastrada
        return { linha: null, bloqueio: 'BLOQUEADO_OUTRA_VARIANTE_NA_TELA' };
    }

    async function criarNovaLinhaViaBotaoAdd(linhaRef) {
        if (!linhaRef || !linhaRef.btnAdd) return null;
        const idProd = linhaRef.idProduto;
        const cod = (linhaRef.codigo || '').toLowerCase();
        const todasAntes = new Set(Array.from(document.querySelectorAll('.detail-grid .row')));
        const containerCarta = linhaRef.row.closest('.detail-grid') || linhaRef.row.parentElement;

        linhaRef.btnAdd.scrollIntoView({ behavior: 'auto', block: 'center' });
        linhaRef.btnAdd.click();
        const inicio = Date.now();
        while (Date.now() - inicio < 3500) {
            await sleep(120);
            const atuais = obterLinhasCarta().filter((l) =>
                ((idProd && l.idProduto === idProd) || (!idProd && cod && l.codigo.toLowerCase() === cod)) &&
                !todasAntes.has(l.row)
            );
            const novaVazia = atuais.find((l) => !linhaEstaOcupada(l)) || atuais[0];
            if (novaVazia) return novaVazia;

            if (containerCarta) {
                const novasNoContainer = Array.from(containerCarta.querySelectorAll('.row'))
                    .filter((r) => !todasAntes.has(r) && r.querySelector('input[name="Estoque[quantidadeestoque]"]'));
                if (novasNoContainer.length) {
                    const obj = montarObjetoLinha(novasNoContainer[0]);
                    if (obj) return obj;
                }
            }
        }
        return null;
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
        let totalUnidades = 0, totalRemocoes = 0, valorTotalEstimado = 0, falhasSelect = 0;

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
            let linhaAlvo = match.linha;
            const criarViaAdd = match.bloqueio === 'CRIAR_VIA_BOTAO_ADD' && !ehZerar;
            const linhaRef = criarViaAdd ? match.linhaRef : linhaAlvo;

            if (!linhaRef) {
                if (match.bloqueio === 'BLOQUEADO_OUTRA_VARIANTE_NA_TELA' || match.bloqueio === 'CRIAR_VIA_BOTAO_ADD') {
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
                plano.push({ linhaAlvo, reg, qtdNum: 0, ehZerar: true, precoFormatado: null, criarViaAdd: false, linhaRef: null });
                continue;
            }

            const precoBruto = reg.preco ?? reg.preco_cadastrado;
            const precoNum = parseNumero(precoBruto);
            const precoFormatado = formatarPrecoParaCampo(precoBruto, linhaRef.minPreco || linhaRef.medPreco);
            if (!Number.isFinite(precoNum) || precoNum <= 0 || !precoFormatado) {
                logPre.push(montarLinhaLog(reg, '', 'IGNORADA_SEM_PRECO', 'Preço vazio ou inválido'));
                continue;
            }

            const refMed = parseNumero(linhaRef.medPreco);
            if (Number.isFinite(refMed) && refMed > 0 && (precoNum > refMed * 3 || precoNum < refMed * 0.25)) {
                alertasPreco.push(`${linhaRef.codigo}: R$ ${precoNum.toFixed(2)} (média: ${linhaRef.medPreco})`);
            }

            const faltantesSelect = [];
            if (reg.idioma && !resolverOpcaoSelect(linhaRef.selIdioma, reg.idioma, { estrito: true })) {
                faltantesSelect.push(`idioma:${reg.idioma}`);
            }
            if (reg.qualidade && !resolverOpcaoSelect(linhaRef.selQualidade, reg.qualidade, { estrito: true })) {
                faltantesSelect.push(`qual:${reg.qualidade}`);
            }
            if (reg.raridade && !resolverOpcaoSelect(linhaRef.selRaridade, reg.raridade, { estrito: true, mapaAliases: ALIASES_RARIDADE_MYP })) {
                faltantesSelect.push(`rar:${reg.raridade}`);
            }
            if (faltantesSelect.length) {
                falhasSelect++;
                linhaRef.row.style.outline = '2px solid #e74c3c';
                logPre.push(montarLinhaLog(
                    reg,
                    '',
                    'ERRO_SELECT_NAO_ENCONTRADO',
                    `Opção não encontrada no MYP (${faltantesSelect.join(', ')})`
                ));
                continue;
            }

            if (!criarViaAdd) usadas.add(linhaAlvo);
            totalUnidades += qtdNum;
            valorTotalEstimado += qtdNum * precoNum;
            plano.push({ linhaAlvo, reg, qtdNum, ehZerar: false, precoFormatado, criarViaAdd, linhaRef });
        }

        function atualizarPainelNaoEnviadas(registrosLog) {
            const pendentesLista = registrosLog.filter((l) => l.sync_resultado !== 'OK' && l.sync_resultado !== 'IGNORADA_JA_ZERADA');
            const logBox = document.getElementById('log-myp-assist');
            if (!logBox) return;
            if (pendentesLista.length) {
                logBox.style.display = 'block';
                logBox.innerHTML = `<strong style="color:#fbbf24;">Não enviadas (${pendentesLista.length}):</strong><br/>` +
                    pendentesLista.map((p) => `• ${p.codigo} (${p.idioma}/${p.raridade}) — ${p.sync_resultado}`).join('<br/>');
            } else {
                logBox.style.display = 'none';
                logBox.innerHTML = '';
            }
        }

        if (!plano.length) {
            gerarCSVLog(colecao, logPre);
            atualizarPainelNaoEnviadas(logPre);
            return alert(`Nenhuma ação pronta para envio.\nErros de select/raridade: ${falhasSelect}\nVariantes extras / bloqueadas: ${variantesExtras.length}\nNão encontradas: ${naoEncontrados.length}`);
        }

        const totalCriarViaAdd = plano.filter((p) => p.criarViaAdd).length;
        const resumo = [
            `Atualizações/Cadastros: ${plano.length - totalRemocoes} (${totalUnidades} unidades)`,
            totalCriarViaAdd ? `Novas variantes via botão +: ${totalCriarViaAdd}` : '',
            `Remoções (Qtd = 0): ${totalRemocoes}`,
            `Valor estimado dos cadastros: R$ ${valorTotalEstimado.toFixed(2).replace('.', ',')}`,
            falhasSelect ? `Erros de select/raridade (bloqueadas): ${falhasSelect}` : '',
            variantesExtras.length ? `Variantes extras / bloqueadas p/ 2ª passada (${variantesExtras.length}): ${variantesExtras.slice(0, 5).join(', ')}` : '',
            naoEncontrados.length ? `Não encontradas na tela: ${naoEncontrados.length}` : '',
            alertasPreco.length ? `\nAtenção - preços fora da média:\n- ${alertasPreco.slice(0, 8).join('\n- ')}` : '',
            `\nExecutar preenchimento agora? (Um CSV de log será baixado ao final)`
        ].filter(Boolean).join('\n');

        if (!confirm(resumo)) return atualizarStatus('Envio cancelado.');

        let sucesso = 0, falhas = 0;
        const logFinal = [...logPre];

        for (let i = 0; i < plano.length; i++) {
            const itemPlano = plano[i];
            const { reg, qtdNum, ehZerar, precoFormatado, criarViaAdd, linhaRef } = itemPlano;
            let linhaAlvo = itemPlano.linhaAlvo;
            const codLog = (linhaAlvo || linhaRef)?.codigo || reg.codigo || '';
            atualizarStatus(`${i + 1}/${plano.length}: ${ehZerar ? 'Zerando' : (criarViaAdd ? 'Criando linha +' : 'Enviando')} ${codLog}...`);

            if (criarViaAdd) {
                linhaAlvo = await criarNovaLinhaViaBotaoAdd(linhaRef);
                if (!linhaAlvo) {
                    falhas++;
                    logFinal.push(montarLinhaLog(reg, '', 'ERRO_CRIAR_LINHA_MYP', 'Não foi possível criar nova linha via botão + (add-estoque)'));
                    await sleep(DELAY_ENTRE_LINHAS_MS);
                    continue;
                }
                usadas.add(linhaAlvo);
            }

            linhaAlvo.row.scrollIntoView({ behavior: 'smooth', block: 'center' });

            if (ehZerar) {
                preencherInput(linhaAlvo.inputQtd, '0');
            } else {
                const faltantesExec = [];
                if (reg.idioma && !definirSelect(linhaAlvo.selIdioma, reg.idioma, { estrito: true })) faltantesExec.push(`idioma:${reg.idioma}`);
                if (reg.qualidade && !definirSelect(linhaAlvo.selQualidade, reg.qualidade, { estrito: true })) faltantesExec.push(`qual:${reg.qualidade}`);
                if (reg.raridade && !definirSelect(linhaAlvo.selRaridade, reg.raridade, { estrito: true, mapaAliases: ALIASES_RARIDADE_MYP })) faltantesExec.push(`rar:${reg.raridade}`);
                if (faltantesExec.length) {
                    falhas++;
                    falhasSelect++;
                    linhaAlvo.row.style.outline = '2px solid #e74c3c';
                    logFinal.push(montarLinhaLog(
                        reg,
                        '',
                        'ERRO_SELECT_NAO_ENCONTRADO',
                        `Opção não encontrada no MYP (${faltantesExec.join(', ')})`
                    ));
                    await sleep(DELAY_ENTRE_LINHAS_MS);
                    continue;
                }
                if (reg.status) definirSelect(linhaAlvo.selStatus, reg.status, { estrito: false });
                await sleep(140);
                preencherInput(linhaAlvo.inputQtd, String(qtdNum));
                await sleep(120);
                preencherInput(linhaAlvo.inputPreco, precoFormatado);
            }

            const resSave = await aguardarSalvamento(linhaAlvo.row, { ehZerar });
            const idEstDepois = (linhaAlvo.row.querySelector('input[name="Estoque[idestoque]"]')?.value || '').trim();

            if (resSave.ok) {
                sucesso++;
                linhaAlvo.row.style.outline = ehZerar ? '2px solid #f59e0b' : '2px solid #2ecc71';
                logFinal.push(montarLinhaLog(
                    reg,
                    idEstDepois,
                    'OK',
                    ehZerar ? 'Zerado no MYP' : 'Salvo no MYP'
                ));
            } else {
                falhas++;
                linhaAlvo.row.style.outline = '2px solid #e74c3c';
                logFinal.push(montarLinhaLog(reg, idEstDepois, resSave.codigoErro || 'FALHA_SALVAMENTO', resSave.detalhe || 'Falha ao salvar no MYP'));
            }
            await sleep(DELAY_ENTRE_LINHAS_MS);
        }

        gerarCSVLog(colecao, logFinal);
        atualizarPainelNaoEnviadas(logFinal);

        atualizarStatus(`Concluído: ${sucesso} ok, ${falhas} falhas, ${falhasSelect} erro(s) de select, ${variantesExtras.length} var. extra(s). Log CSV baixado.`);
        alert([
            `Processo finalizado e Log de Confirmação baixado!`,
            `Sucesso: ${sucesso}`,
            `Falhas de salvamento: ${falhas}`,
            `Erros de select/raridade (bloqueadas): ${falhasSelect}`,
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
        const jogo = detectarJogoTelaMyp();
        const badgeCor = jogo === 'PKM' ? '#eab308;color:#0f172a' : '#2563eb;color:#fff';
        painel.innerHTML = `
            <div style="font-weight:700;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;">
                <span>MYP Cadastro Assistido <span style="font-size:10px;padding:1px 5px;border-radius:4px;background:${badgeCor};margin-left:4px;">${jogo}</span></span><span style="font-size:10px;color:#94a3b8;">v2.0.2</span>
            </div>
            <div style="display:flex;gap:6px;margin-bottom:6px;">
                <button id="btn-export-myp" type="button" style="flex:1;padding:6px;background:#2563eb;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;">Exportar CSV</button>
                <button id="btn-export-estoque-myp" type="button" style="flex:1;padding:6px;background:#7c3aed;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;">Exportar Estoque</button>
            </div>
            <div style="margin-bottom:6px;">
                <button id="btn-import-myp" type="button" style="width:100%;padding:7px 8px;background:#059669;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;">Importar CSV e Preencher</button>
            </div>
            <div style="display:flex;gap:6px;margin-bottom:6px;">
                <button id="btn-cotar-livro-myp" type="button" style="flex:1;padding:6px;background:#0891b2;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;">Cotar Livro (Fila)</button>
                <button id="btn-pausar-livro-myp" type="button" style="display:none;padding:6px 8px;background:#475569;color:#fff;border:none;border-radius:6px;cursor:pointer;font-size:11px;">Pausar</button>
                <button id="btn-cancelar-livro-myp" type="button" style="display:none;padding:6px 8px;background:#dc2626;color:#fff;border:none;border-radius:6px;cursor:pointer;font-size:11px;">Parar</button>
            </div>
            <button id="btn-download-log-myp" type="button" style="display:none;width:100%;margin-bottom:6px;padding:6px;background:#d97706;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;">Baixar Último Log (CSV)</button>
            <input id="input-file-myp" type="file" accept=".csv,text/csv" style="display:none;" />
            <input id="input-fila-livro-myp" type="file" accept=".json,.csv,application/json,text/csv" style="display:none;" />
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
        const filaInput = document.getElementById('input-fila-livro-myp');
        document.getElementById('btn-cotar-livro-myp').addEventListener('click', () => filaInput.click());
        document.getElementById('btn-pausar-livro-myp').addEventListener('click', () => {
            filaLivroEstado.pausado = !filaLivroEstado.pausado;
            document.getElementById('btn-pausar-livro-myp').textContent = filaLivroEstado.pausado ? 'Retomar' : 'Pausar';
        });
        document.getElementById('btn-cancelar-livro-myp').addEventListener('click', () => {
            filaLivroEstado.cancelado = true;
        });
        filaInput.addEventListener('change', (e) => {
            if (e.target.files?.[0]) processarFilaCotacaoLivro(e.target.files[0]).finally(() => { filaInput.value = ''; });
        });
    }

    const MAPA_IDIOMA_MYP = {
        portugues: 'PT',
        ingles: 'EN',
        espanhol: 'ES',
        japones: 'JP',
        frances: 'FR',
        alemao: 'GR',
        italiano: 'IT',
        coreano: 'KO',
        chines: 'CH',
    };

    const QUALIDADES_CONHECIDAS = new Set(['M', 'NM', 'SP', 'MP', 'HP', 'D', 'DM', 'NEAR MINT', 'SLIGHTLY PLAYED', 'MODERATELY PLAYED', 'HEAVILY PLAYED', 'DAMAGED']);

    function normSemAcento(str) {
        return String(str || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim().toLowerCase();
    }

    function parseCentavosMyp(str) {
        if (str === null || str === undefined) return 0;
        const limpo = String(str).replace(/\u00a0/g, ' ').replace(/R\$/gi, '').replace(/\s+/g, '');
        const m = limpo.match(/-?[\d.,]+/);
        if (!m) return 0;
        let numStr = m[0];
        const neg = numStr.startsWith('-');
        numStr = numStr.replace(/^-/, '');
        if (numStr.includes(',') && numStr.includes('.')) numStr = numStr.replace(/\./g, '').replace(',', '.');
        else if (numStr.includes(',')) numStr = numStr.replace(',', '.');
        const val = Number(numStr);
        if (!Number.isFinite(val)) return 0;
        const cent = Math.round(val * 100);
        return neg ? -cent : cent;
    }

    function mapearIdiomaMyp(title) {
        const key = normSemAcento(title);
        return MAPA_IDIOMA_MYP[key] || (title ? title.trim().slice(0, 2).toUpperCase() : '');
    }

    function extrairPedidoVendaMyp() {
        const article = document.querySelector('article#pedido-view');
        if (!article) return null;

        const tituloEl = article.querySelector('h1.titulo-com-destaque-azul b');
        const comentEl = document.querySelector('#comentarios[data-idpedido]');
        const urlMatch = window.location.pathname.match(/\/pedido\/(\d+)/);
        const pedidoId = (limparTexto(tituloEl).replace(/\D+/g, '')) ||
            (comentEl?.getAttribute('data-idpedido') || '').replace(/\D+/g, '') ||
            (urlMatch ? urlMatch[1] : '');

        const dataTxt = limparTexto(article.querySelector('.pedido-view-titulo-data'));
        const dm = dataTxt.match(/(\d{2})\/(\d{2})\/(\d{4})/);
        const dataIso = dm ? `${dm[3]}-${dm[2]}-${dm[1]}` : obterDataLocal();

        const etapasTxt = Array.from(article.querySelectorAll('#status-box .linha-status .estado-etapa'))
            .map((el) => limparTexto(el))
            .join(' ');
        const statusPagamento = /pago/i.test(etapasTxt) ? 'PAGO' : 'PENDENTE';

        // Comprador: captura nome, apelido_myp, CPF, e-mail e endereço completo de #comprador-box (apenas clipboard local)
        const nomeNickEl = article.querySelector('#comprador-box .pedido-nome-nick a') ||
            article.querySelector('#comprador-box .pedido-nome-nick');
        const nomeNickTxt = limparTexto(nomeNickEl);
        let compNome = nomeNickTxt;
        let compApelido = '';
        const nm = nomeNickTxt.match(/^(.*?)\s*\(([^)]+)\)\s*$/);
        if (nm) {
            compNome = nm[1].trim();
            compApelido = nm[2].trim();
        }

        let compCidade = '';
        let compCpf = '';
        let compEmail = '';
        let compCep = '';
        let compLogradouro = '';
        let compNumero = '';
        let compComplemento = '';
        let compBairro = '';
        let compUf = '';

        article.querySelectorAll('#comprador-box .view-field').forEach((vf) => {
            const labelEl = vf.querySelector('label, strong, .view-field-label');
            const labelTxt = normSemAcento(limparTexto(labelEl)).replace(/:$/, '');
            const cloneVf = vf.cloneNode(true);
            cloneVf.querySelectorAll('label, strong, .view-field-label').forEach((el) => el.remove());
            const valor = limparTexto(cloneVf);

            if (labelTxt === 'cpf' || vf.classList.contains('comprador-cpfusuario') || vf.querySelector('.comprador-cpfusuario')) {
                const cpfEl = vf.querySelector('.comprador-cpfusuario');
                const brutoCpf = cpfEl ? limparTexto(cpfEl) : valor;
                const mCpf = brutoCpf.match(/\d{3}\.?\d{3}\.?\d{3}-?\d{2}/);
                compCpf = mCpf ? mCpf[0] : brutoCpf;
            } else if (labelTxt.startsWith('endereco')) {
                let restoEnd = valor;
                const idxComp = restoEnd.indexOf(' - ');
                if (idxComp >= 0) {
                    compComplemento = restoEnd.slice(idxComp + 3).trim();
                    restoEnd = restoEnd.slice(0, idxComp).trim();
                }
                const idxNum = restoEnd.lastIndexOf(',');
                if (idxNum >= 0) {
                    compLogradouro = restoEnd.slice(0, idxNum).trim();
                    compNumero = restoEnd.slice(idxNum + 1).trim();
                } else {
                    compLogradouro = restoEnd;
                }
            } else if (labelTxt.startsWith('bairro')) {
                compBairro = valor;
            } else if (labelTxt.startsWith('cidade')) {
                const partesCid = valor.split(' - ').map((s) => s.trim()).filter(Boolean);
                if (partesCid.length >= 3) {
                    compCidade = partesCid[0];
                    if (/^[a-zA-Z]{2}$/.test(partesCid[1])) compUf = partesCid[1].toUpperCase();
                    const mCep = partesCid.slice(2).join(' - ').match(/\d{5}-?\d{3}/);
                    if (mCep) compCep = mCep[0];
                } else if (partesCid.length === 2) {
                    compCidade = partesCid[0];
                    if (/^[a-zA-Z]{2}$/.test(partesCid[1])) {
                        compUf = partesCid[1].toUpperCase();
                    } else {
                        const mCep = partesCid[1].match(/\d{5}-?\d{3}/);
                        if (mCep) compCep = mCep[0];
                    }
                } else {
                    const mCep = valor.match(/\d{5}-?\d{3}/);
                    if (mCep) compCep = mCep[0];
                    compCidade = valor.replace(/\d{5}-?\d{3}/, '').replace(/\s*-\s*$/, '').trim();
                }
            } else if (labelTxt === 'email' || labelTxt === 'e-mail') {
                compEmail = valor;
            }
        });

        let codigoRastreio = '';
        let transportadora = '';
        const rastreioEl = article.querySelector('#status-box .icone-copiar-rastreio[data-codigo]');
        if (rastreioEl) {
            codigoRastreio = (rastreioEl.getAttribute('data-codigo') || '').trim();
            const spanPai = rastreioEl.closest('span') || rastreioEl.parentElement;
            const spanTxt = limparTexto(spanPai);
            const idxDoisPontos = spanTxt.indexOf(':');
            if (idxDoisPontos > 0) {
                transportadora = spanTxt.slice(0, idxDoisPontos).trim();
            }
        } else {
            article.querySelectorAll('#status-box .view-field').forEach((vf) => {
                if (codigoRastreio) return;
                const labelEl = vf.querySelector('label, strong, .view-field-label');
                const labelTxt = normSemAcento(limparTexto(labelEl)).replace(/:$/, '');
                if (labelTxt.startsWith('rastreio')) {
                    const link = vf.querySelector('a');
                    codigoRastreio = limparTexto(link || vf).replace(/^rastreio\s*:?\s*/i, '').trim();
                }
            });
        }

        let subtotalCentavos = 0;
        let freteRecebidoCentavos = 0;
        let freteModalidade = '';
        let taxaMypCentavos = 0;
        let taxaPct = 0;
        let liquidoMypCentavos = 0;

        const linhasValores = article.querySelectorAll('#valores-box .sticky-card .carrinho-subtotal, #valores-box .carrinho-subtotal');
        linhasValores.forEach((linha) => {
            if (linha.classList.contains('total')) {
                const paragrafos = linha.querySelectorAll('p');
                if (paragrafos.length) {
                    paragrafos.forEach((p) => {
                        const txtP = limparTexto(p).replace(/\u00a0/g, ' ');
                        if (/comiss|taxa/i.test(txtP)) {
                            taxaMypCentavos = Math.abs(parseCentavosMyp(txtP));
                            const pm = txtP.match(/(\d+(?:[.,]\d+)?)\s*%/);
                            if (pm) taxaPct = parseFloat(pm[1].replace(',', '.'));
                        } else if (/voc[eê]\s+recebe|l[ií]quido/i.test(txtP)) {
                            liquidoMypCentavos = parseCentavosMyp(txtP);
                        }
                    });
                } else {
                    const txt = limparTexto(linha).replace(/\u00a0/g, ' ');
                    if (/voc[eê]\s+recebe|l[ií]quido/i.test(txt)) {
                        liquidoMypCentavos = parseCentavosMyp(txt);
                    }
                }
                return;
            }

            const txt = limparTexto(linha).replace(/\u00a0/g, ' ');
            const valEl = linha.querySelector('.carrinho-subtotal-valor') || linha.querySelector('.moeda, span:last-child, b:last-child') || linha;
            const cent = parseCentavosMyp(limparTexto(valEl) || txt);

            if (/subtotal/i.test(txt)) {
                subtotalCentavos = cent;
            } else if (/frete/i.test(txt)) {
                freteRecebidoCentavos = cent;
                const destEl = linha.querySelector('.label-destaque');
                if (destEl) {
                    freteModalidade = limparTexto(destEl).replace(/^\(|\)$/g, '').trim();
                } else {
                    const fm = txt.match(/frete\s*(?:\(([^)]+)\)|-\s*([^R$]+))/i);
                    if (fm) freteModalidade = (fm[1] || fm[2] || '').trim();
                }
            } else if (/comiss|taxa/i.test(txt)) {
                taxaMypCentavos = Math.abs(cent);
                const pm = txt.match(/(\d+(?:[.,]\d+)?)\s*%/);
                if (pm) taxaPct = parseFloat(pm[1].replace(',', '.'));
            } else if (/l[ií]quido|voc[eê]\s+recebe/i.test(txt)) {
                liquidoMypCentavos = cent;
            }
        });

        if (liquidoMypCentavos === 0 && subtotalCentavos > 0) {
            liquidoMypCentavos = subtotalCentavos + freteRecebidoCentavos - taxaMypCentavos;
        }

        const itens = [];
        article.querySelectorAll('.carrinho-itens .carrinho-item-card').forEach((card) => {
            const linkEl = card.querySelector('.carrinho-item-name .h3 a');
            const href = linkEl?.getAttribute('href') || '';
            const idProdMatch = href.match(/\/produto\/(\d+)/);

            const statusEl = card.querySelector('.carrinho-item-status');
            const flagEl = statusEl?.querySelector('.flag-icon');
            const idioma = mapearIdiomaMyp(flagEl?.getAttribute('title') || '');

            let raridade = '';
            let qualidade = '';
            if (statusEl) {
                const cloneStatus = statusEl.cloneNode(true);
                cloneStatus.querySelectorAll('.flag-icon, .badge-obs').forEach((el) => el.remove());
                const segs = limparTexto(cloneStatus)
                    .split('·')
                    .map((s) => s.trim())
                    .filter((s) => s && !/^(?:1st|unlimited|limited|1a?\s*ed)/i.test(s));
                const restantes = [];
                for (const seg of segs) {
                    if (!qualidade && (/^(?:M|NM|SP|MP|HP|D|DM)(?:\s*-|\b)/i.test(seg) || QUALIDADES_CONHECIDAS.has(seg.toUpperCase()))) {
                        qualidade = seg;
                    } else {
                        restantes.push(seg);
                    }
                }
                if (restantes.length) {
                    raridade = restantes[0];
                }
            }

            const qtdTxt = limparTexto(card.querySelector('.carrinho-detalhe-item-qtd .h2'));
            const quantidade = parseInt(qtdTxt.replace(/\D+/g, ''), 10) || 1;

            const precoEl = card.querySelector('.carrinho-detalhe-item-qtd .h3');
            let precoUnitCentavos = 0;
            if (precoEl) {
                const clonePreco = precoEl.cloneNode(true);
                clonePreco.querySelectorAll('.moeda-promocao').forEach((el) => el.remove());
                precoUnitCentavos = parseCentavosMyp(limparTexto(clonePreco));
            }

            const totalCentavos = parseCentavosMyp(limparTexto(card.querySelector('.carrinho-item-valor-total'))) ||
                (quantidade * precoUnitCentavos);

            itens.push({
                idestoque_myp: (card.dataset.idestoque || '').trim(),
                idproduto: idProdMatch ? idProdMatch[1] : '',
                codigo: limparTexto(card.querySelector('.carrinho-item-codigo')),
                nome: limparTexto(linkEl || card.querySelector('.carrinho-item-name .h3')),
                idioma,
                raridade,
                qualidade,
                quantidade,
                preco_unitario_centavos: precoUnitCentavos,
                total_centavos: totalCentavos,
            });
        });

        return {
            schema: 'controle_ygo_pedido_myp_v1',
            pedido_id: pedidoId,
            data: dataIso,
            status_pagamento: statusPagamento,
            comprador: {
                nome: compNome,
                apelido_myp: compApelido,
                cidade: compCidade,
                cpf: compCpf,
                email: compEmail,
                cep: compCep,
                logradouro: compLogradouro,
                numero: compNumero,
                complemento: compComplemento,
                bairro: compBairro,
                uf: compUf,
            },
            rastreio: {
                codigo_rastreio: codigoRastreio,
                transportadora,
            },
            valores: {
                subtotal_centavos: subtotalCentavos,
                frete_recebido_centavos: freteRecebidoCentavos,
                frete_modalidade: freteModalidade,
                taxa_myp_centavos: taxaMypCentavos,
                taxa_pct: taxaPct,
                liquido_myp_centavos: liquidoMypCentavos,
            },
            itens,
        };
    }

    function ehPedidoDeVenda(article) {
        const temBreadcrumbVendas = Boolean(
            document.querySelector('.breadcrumb a[href*="/vendas"], nav a[href*="/vendas"], a[href*="/vendas"]')
        );
        const linhasTotal = Array.from(article.querySelectorAll('#valores-box .carrinho-subtotal.total, #valores-box .carrinho-subtotal'));
        const temComissao = linhasTotal.some((el) => /comiss/i.test(limparTexto(el)));
        return temBreadcrumbVendas || temComissao;
    }

    function abrirModalFallbackJson(jsonStr) {
        let modal = document.getElementById('myp-assist-json-fallback');
        if (!modal) {
            modal = document.createElement('div');
            modal.id = 'myp-assist-json-fallback';
            modal.style.cssText = 'position:fixed;inset:0;z-index:100000;background:rgba(0,0,0,0.7);display:flex;align-items:center;justify-content:center;';
            modal.innerHTML = `
                <div style="background:#141a24;color:#f1f5f9;border:1px solid #334155;border-radius:10px;padding:14px;width:520px;max-width:92vw;font-family:system-ui,sans-serif;">
                    <div style="font-weight:700;margin-bottom:8px;">Copiar JSON do Pedido (Ctrl+C)</div>
                    <textarea id="myp-assist-json-ta" rows="10" style="width:100%;background:#0f172a;color:#e2e8f0;border:1px solid #334155;border-radius:6px;padding:8px;font-size:11px;font-family:monospace;"></textarea>
                    <div style="margin-top:8px;text-align:right;">
                        <button id="myp-assist-json-close" type="button" style="padding:6px 12px;background:#334155;color:#fff;border:none;border-radius:6px;cursor:pointer;">Fechar</button>
                    </div>
                </div>
            `;
            document.body.appendChild(modal);
            document.getElementById('myp-assist-json-close').addEventListener('click', () => { modal.style.display = 'none'; });
        }
        const ta = document.getElementById('myp-assist-json-ta');
        ta.value = jsonStr;
        modal.style.display = 'flex';
        ta.focus();
        ta.select();
    }

    function criarPainelPedido(article) {
        if (document.getElementById('myp-assist-panel')) return;
        const painel = document.createElement('div');
        painel.id = 'myp-assist-panel';
        painel.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:99999;background:#141a24;color:#f1f5f9;border:1px solid #334155;border-radius:10px;padding:12px 14px;box-shadow:0 10px 25px rgba(0,0,0,0.45);font-family:system-ui,-apple-system,sans-serif;font-size:12px;width:300px';

        const isVenda = ehPedidoDeVenda(article);
        const jogo = detectarJogoTelaMyp();
        const badgeCor = jogo === 'PKM' ? '#eab308;color:#0f172a' : '#2563eb;color:#fff';
        painel.innerHTML = `
            <div style="font-weight:700;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;">
                <span>MYP Pedido Assistido <span style="font-size:10px;padding:1px 5px;border-radius:4px;background:${badgeCor};margin-left:4px;">${jogo}</span></span><span style="font-size:10px;color:#94a3b8;">v2.0.2</span>
            </div>
            ${isVenda
                ? `<button id="btn-copiar-pedido-ygo" type="button" style="width:100%;padding:8px 10px;background:#2563eb;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;margin-bottom:6px;">Copiar Pedido p/ Controle YGO</button>
                   <div id="status-myp-assist" style="color:#cbd5e1;font-size:11px;line-height:1.35;">Pedido de venda detectado.</div>`
                : `<div id="status-myp-assist" style="color:#94a3b8;font-size:11px;line-height:1.35;">Tela de compra — exportação desativada.</div>`
            }
        `;
        document.body.appendChild(painel);
        statusEl = document.getElementById('status-myp-assist');

        if (isVenda) {
            document.getElementById('btn-copiar-pedido-ygo').addEventListener('click', async () => {
                const dados = extrairPedidoVendaMyp();
                if (!dados || !dados.itens.length) {
                    atualizarStatus('Nenhum item encontrado neste pedido.');
                    return;
                }
                const jsonStr = JSON.stringify(dados, null, 2);
                try {
                    await navigator.clipboard.writeText(jsonStr);
                    atualizarStatus(`Pedido #${dados.pedido_id} copiado (${dados.itens.length} item(ns))!`);
                } catch (_err) {
                    abrirModalFallbackJson(jsonStr);
                    atualizarStatus('Permissão de clipboard bloqueada; copie manualmente.');
                }
            });
        }
    }

    const filaLivroEstado = { ativo: false, pausado: false, cancelado: false };

    function ehPaginaProdutoMyp() {
        return /\/(yugioh|pokemon)\/produto\//i.test(window.location.pathname || '');
    }

    function extrairIdProdutoUrl(urlStr) {
        const m = String(urlStr || '').match(/\/produto\/(\d+)/i);
        return m ? m[1] : '';
    }

    function extrairMetaProdutoDoc(doc, fallback = {}) {
        const tituloEl = doc.querySelector('h1, .produto-titulo, .card-title');
        const nomeRaw = fallback.nome || limparTexto(tituloEl);
        let codigo = fallback.codigo || '';
        if (!codigo) {
            const mCod = doc.body?.innerText?.match(/\b([A-Z0-9]{2,6}-[A-Z0-9]{2,6})\b/);
            if (mCod) codigo = mCod[1];
        }
        const idproduto = fallback.idproduto || extrairIdProdutoUrl(fallback.url || window.location.href);
        const jogo = /\/pokemon\//i.test(fallback.url || window.location.pathname || '') ? 'PKM' : (fallback.jogo || detectarJogoTelaMyp());
        return { idproduto, codigo, nome: nomeRaw, jogo };
    }

    function limparRaridadeLivroMyp(raw) {
        return String(raw || '')
            .replace(/\s*,\s*(?:1st(?:\s+edition)?|unlimited|limited)\s*$/i, '')
            .replace(/\b(?:1st(?:\s+edition)?|unlimited)\b/gi, '')
            .replace(/,\s*$/, '')
            .replace(/\s+/g, ' ')
            .trim();
    }

    function extrairIdiomaCelulaMyp(tdQual, txtFallback) {
        const flag = tdQual?.querySelector('.flag-icon');
        if (flag) {
            const title = flag.getAttribute('title') || '';
            if (title) return mapearIdiomaMyp(title);
            const bg = flag.getAttribute('style') || '';
            if (/\/br\.svg/i.test(bg)) return 'PT';
            if (/\/us\.svg|\/gb\.svg/i.test(bg)) return 'EN';
            if (/\/es\.svg/i.test(bg)) return 'ES';
            if (/\/jp\.svg/i.test(bg)) return 'JP';
            if (/\/fr\.svg/i.test(bg)) return 'FR';
            if (/\/de\.svg/i.test(bg)) return 'GR';
            if (/\/it\.svg/i.test(bg)) return 'IT';
            if (/\/kr\.svg/i.test(bg)) return 'KO';
            if (/\/cn\.svg/i.test(bg)) return 'CH';
        }
        const mIdi = String(txtFallback || '').match(/\b(PT|EN|ES|JP|FR|IT|GR|KO|CH|Portugu[eê]s|Ingl[eê]s)\b/i);
        return mIdi ? mapearIdiomaMyp(mIdi[1]) : 'PT';
    }

    function extrairQualidadeCelulaMyp(tdQual, txtFallback) {
        const chip = tdQual?.querySelector('.qualidade-texto .chip-inline, .qualidade-texto span[title]');
        if (chip) {
            const title = chip.getAttribute('title') || '';
            const mTitle = title.match(/^(NM|SP|MP|HP|DMG|DM|D|M)\b/i);
            if (mTitle) {
                const q = mTitle[1].toUpperCase();
                return (q === 'M') ? 'NM' : (q === 'DMG' || q === 'DM' ? 'D' : q);
            }
            const clone = chip.cloneNode(true);
            clone.querySelectorAll('.flag-icon').forEach((el) => el.remove());
            const sigla = limparTexto(clone).toUpperCase();
            if (QUALIDADES_CONHECIDAS.has(sigla)) {
                return (sigla === 'M') ? 'NM' : (sigla === 'DMG' || sigla === 'DM' ? 'D' : sigla);
            }
        }
        const mQual = String(txtFallback || '').match(/\b(Near Mint|Slightly Played|Moderately Played|Heavily Played|Damaged|NM|SP|MP|HP|DMG|M)\b/i);
        if (mQual) {
            const q = mQual[1].toUpperCase();
            if (q === 'NEAR MINT' || q === 'M') return 'NM';
            if (q === 'SLIGHTLY PLAYED') return 'SP';
            if (q === 'MODERATELY PLAYED') return 'MP';
            if (q === 'HEAVILY PLAYED') return 'HP';
            if (q === 'DAMAGED' || q === 'DMG') return 'D';
            return q;
        }
        return 'NM';
    }

    function extrairPrecoCelulaMyp(tdPreco, txtFallback) {
        const moedaEl = tdPreco?.querySelector('.moeda');
        if (moedaEl) {
            const clone = moedaEl.cloneNode(true);
            clone.querySelectorAll('.moeda-promocao').forEach((el) => el.remove());
            const val = parseCentavosMyp(limparTexto(clone));
            if (val > 0) return val;
        }
        const precosMatch = String(txtFallback || '').match(/R\$\s*[\d.,]+/gi);
        if (precosMatch && precosMatch.length) {
            return parseCentavosMyp(precosMatch[precosMatch.length - 1]);
        }
        return 0;
    }

    function extrairOfertasDeDocumento(doc, meta = {}) {
        const ofertas = [];
        const chavesVistas = new Set();
        let idprodutoFinal = String(meta.idproduto || '');

        const linhasReais = Array.from(
            doc.querySelectorAll('#lista-anuncio-lojistas-certificados tbody tr[data-key], #lista-anuncio-demais-vendedores tbody tr[data-key]')
        ).filter((tr) => !tr.closest('#estoque_usuario_logado'));

        if (linhasReais.length) {
            for (const tr of linhasReais) {
                const key = tr.getAttribute('data-key') || '';
                if (key && chavesVistas.has(key)) continue;
                if (key) chavesVistas.add(key);

                if (!idprodutoFinal) {
                    const msgLink = tr.querySelector('a.btn-mensagem[href*="idproduto="]');
                    const mId = (msgLink?.getAttribute('href') || '').match(/idproduto=(\d+)/i);
                    if (mId) idprodutoFinal = mId[1];
                }

                const tdVend = tr.querySelector('td.estoque-lista-nomevendedor');
                const tdRar = tr.querySelector('td.estoque-lista-nomeenfoil');
                const tdQual = tr.querySelector('td.estoque-lista-qualidadenome');
                const tdQtd = tr.querySelector('td.estoque-lista-quantidadeestoque');
                const tdPreco = tr.querySelector('td.estoque-lista-precoestoque');

                const precoCentavos = extrairPrecoCelulaMyp(tdPreco, limparTexto(tr));
                if (!precoCentavos || precoCentavos <= 0) continue;

                let vendedor = '';
                const vendEl = tdVend?.querySelector('a.nome-vendedor-apelido');
                if (vendEl) vendedor = limparTexto(vendEl) || vendEl.getAttribute('title') || '';

                const raridade = limparRaridadeLivroMyp(limparTexto(tdRar));
                const idioma = extrairIdiomaCelulaMyp(tdQual, '');
                const qualidade = extrairQualidadeCelulaMyp(tdQual, '');

                let quantidade = 1;
                if (tdQtd) {
                    const qNum = parseInt(limparTexto(tdQtd).replace(/\D+/g, ''), 10);
                    if (qNum > 0) quantidade = qNum;
                }

                ofertas.push({
                    raridade,
                    qualidade,
                    idioma,
                    quantidade,
                    preco_centavos: precoCentavos,
                    vendedor: vendedor.trim(),
                });
            }
        } else {
            const linhasFallback = Array.from(doc.querySelectorAll('table tbody tr, .estoque-row, .oferta-item, .list-group-item'))
                .filter((tr) => !tr.closest('#estoque_usuario_logado'));
            for (const tr of linhasFallback) {
                const txt = limparTexto(tr);
                if (!txt || !/R\$\s*[\d.,]+/i.test(txt)) continue;
                const precoCentavos = extrairPrecoCelulaMyp(tr, txt);
                if (!precoCentavos || precoCentavos <= 0) continue;
                const qualidade = extrairQualidadeCelulaMyp(tr, txt);
                const idioma = extrairIdiomaCelulaMyp(tr, txt);
                let raridade = '';
                const rarEl = tr.querySelector('.raridade, .foil, [data-raridade], [title*="Rare"], [title*="Foil"]');
                if (rarEl) raridade = limparRaridadeLivroMyp(limparTexto(rarEl) || rarEl.getAttribute('title') || '');
                let quantidade = 1;
                const mQtd = txt.match(/\b(\d+)\s*(?:un|x|disp)/i);
                if (mQtd && parseInt(mQtd[1], 10) > 0) quantidade = parseInt(mQtd[1], 10);
                const vendEl = tr.querySelector('a.nome-vendedor-apelido, a[href*="/usuario/"], a[href*="/loja/"], .vendedor, .seller');
                const vendedor = vendEl ? limparTexto(vendEl) : '';
                ofertas.push({ raridade, qualidade, idioma, quantidade, preco_centavos: precoCentavos, vendedor: vendedor.trim() });
            }
        }

        return {
            schema: 'controle_ygo_livro_myp_v1',
            idproduto: idprodutoFinal,
            codigo: String(meta.codigo || ''),
            nome: String(meta.nome || ''),
            jogo: String(meta.jogo || 'YGO'),
            ofertas,
        };
    }

    const ALIASES_RARIDADE_LIVRO = {
        qcsr: 'quarter century secret rare',
        qcr: 'quarter century secret rare',
        'quarter century secret': 'quarter century secret rare',
        'quarter century': 'quarter century secret rare',
        'rara secreta quarto de seculo': 'quarter century secret rare',
        'quarto de seculo': 'quarter century secret rare',
        scr: 'secret rare',
        secret: 'secret rare',
        secreta: 'secret rare',
        'rara secreta': 'secret rare',
        psr: 'prismatic secret rare',
        'prismatic secret': 'prismatic secret rare',
        'secreta prismatica': 'prismatic secret rare',
        'rara secreta prismatica': 'prismatic secret rare',
        pcr: "prismatic collector's rare",
        'prismatic collectors rare': "prismatic collector's rare",
        'prismatic collector rare': "prismatic collector's rare",
        pur: 'prismatic ultimate rare',
        'prismatic ultimate': 'prismatic ultimate rare',
        cr: "collector's rare",
        'collectors rare': "collector's rare",
        'collector rare': "collector's rare",
        'rara de colecionador': "collector's rare",
        colecionador: "collector's rare",
        ulti: 'ultimate rare',
        ult: 'ultimate rare',
        'ultimate rara': 'ultimate rare',
        'rara definitiva': 'ultimate rare',
        ur: 'ultra rare',
        ultra: 'ultra rare',
        'ultra rara': 'ultra rare',
        sr: 'super rare',
        super: 'super rare',
        'super rara': 'super rare',
        r: 'rare',
        rara: 'rare',
        c: 'common',
        comum: 'common',
        gr: 'ghost rare',
        ghost: 'ghost rare',
        'ghost rara': 'ghost rare',
        'rara fantasma': 'ghost rare',
        fantasma: 'ghost rare',
        starlight: 'starlight rare',
        'starlight rara': 'starlight rare',
        slr: 'starlight rare',
        'gold rara': 'gold rare',
        'rara dourada': 'gold rare',
    };

    function normalizarRaridadeJs(raw) {
        const limpo = normSemAcento(limparRaridadeLivroMyp(raw));
        if (!limpo) return '';
        if (ALIASES_RARIDADE_LIVRO[limpo]) return ALIASES_RARIDADE_LIVRO[limpo];
        const semPonto = limpo.replace(/['.]/g, '');
        if (ALIASES_RARIDADE_LIVRO[semPonto]) return ALIASES_RARIDADE_LIVRO[semPonto];
        return limpo;
    }

    function extrairPaginacaoLivroDoc(doc, urlAtual = '') {
        const lerMax = (seletor) => {
            let maxP = 1;
            let sampleHref = '';
            const container = doc.querySelector(seletor);
            if (!container) return { maxPage: 1, sampleHref: '' };
            for (const a of container.querySelectorAll('ul.pagination a[data-page]')) {
                const dp = parseInt(a.getAttribute('data-page'), 10);
                if (Number.isFinite(dp) && dp + 1 > maxP) maxP = dp + 1;
                if (!sampleHref && a.getAttribute('href')) sampleHref = a.getAttribute('href');
            }
            return { maxPage: maxP, sampleHref };
        };
        const cert = lerMax('#lista-anuncio-lojistas-certificados');
        const outros = lerMax('#lista-anuncio-demais-vendedores');
        let baseUrl = urlAtual || window.location.href;
        const hrefRef = cert.sampleHref || outros.sampleHref;
        if (hrefRef) {
            try {
                const u = new URL(hrefRef, window.location.origin);
                u.searchParams.delete('estoque-cert-page');
                u.searchParams.delete('estoque-outros-page');
                u.searchParams.delete('_pjax');
                baseUrl = u.toString();
            } catch (_err) {
                // mantém urlAtual
            }
        }
        return {
            maxPageCert: cert.maxPage,
            maxPageOutros: outros.maxPage,
            baseUrl,
        };
    }

    function extrairOfertasPorSecaoDoc(doc) {
        const lerSecao = (seletor) => {
            const itens = [];
            const linhas = Array.from(doc.querySelectorAll(`${seletor} tbody tr[data-key]`))
                .filter((tr) => !tr.closest('#estoque_usuario_logado'));
            for (const tr of linhas) {
                const key = tr.getAttribute('data-key') || '';
                const tdVend = tr.querySelector('td.estoque-lista-nomevendedor');
                const tdRar = tr.querySelector('td.estoque-lista-nomeenfoil');
                const tdQual = tr.querySelector('td.estoque-lista-qualidadenome');
                const tdQtd = tr.querySelector('td.estoque-lista-quantidadeestoque');
                const tdPreco = tr.querySelector('td.estoque-lista-precoestoque');
                const precoCentavos = extrairPrecoCelulaMyp(tdPreco, limparTexto(tr));
                if (!precoCentavos || precoCentavos <= 0) continue;
                const vendEl = tdVend?.querySelector('a.nome-vendedor-apelido');
                const vendedor = vendEl ? (limparTexto(vendEl) || vendEl.getAttribute('title') || '') : '';
                const raridade = limparRaridadeLivroMyp(limparTexto(tdRar));
                const idioma = extrairIdiomaCelulaMyp(tdQual, '');
                const qualidade = extrairQualidadeCelulaMyp(tdQual, '');
                let quantidade = 1;
                if (tdQtd) {
                    const qNum = parseInt(limparTexto(tdQtd).replace(/\D+/g, ''), 10);
                    if (qNum > 0) quantidade = qNum;
                }
                itens.push({
                    key,
                    raridade,
                    rar_norm: normalizarRaridadeJs(raridade),
                    qualidade,
                    idioma,
                    quantidade,
                    preco_centavos: precoCentavos,
                    vendedor: vendedor.trim(),
                });
            }
            return itens;
        };
        return {
            cert: lerSecao('#lista-anuncio-lojistas-certificados'),
            outros: lerSecao('#lista-anuncio-demais-vendedores'),
        };
    }

    function montarUrlPaginadaLivro(baseUrl, pCert, pOutros) {
        const u = new URL(baseUrl, window.location.origin);
        u.searchParams.set('estoque-cert-page', String(Math.max(1, pCert)));
        u.searchParams.set('estoque-outros-page', String(Math.max(1, pOutros)));
        u.searchParams.set('per-page', '10');
        u.searchParams.delete('_pjax');
        return u.toString();
    }

    async function coletarOfertasComPaginacaoInteligente(urlInicial, meta, raridadesAlvo = [], opts = {}) {
        const MAX_PAGINAS_EXTRA = opts.maxPaginasExtra || 12;
        const todas = new Map();
        const contagemPorRar = new Map();
        const registrar = (lista) => {
            for (const o of lista) {
                const k = o.key || `${o.vendedor}|${o.rar_norm}|${o.qualidade}|${o.idioma}|${o.preco_centavos}|${todas.size}`;
                if (todas.has(k)) continue;
                todas.set(k, o);
                if (o.rar_norm) contagemPorRar.set(o.rar_norm, (contagemPorRar.get(o.rar_norm) || 0) + 1);
            }
        };
        const alvosNorm = Array.from(new Set((raridadesAlvo || []).map(normalizarRaridadeJs).filter(Boolean)));
        const faltandoAlvos = () => alvosNorm.filter((r) => (contagemPorRar.get(r) || 0) < 2);
        const paginasVisitadas = new Set();

        const resp1 = await fetch(urlInicial, { credentials: 'same-origin' });
        if (!resp1.ok) return { ...meta, ofertas: [], paginas_lidas: 0 };
        const html1 = await resp1.text();
        const doc1 = new DOMParser().parseFromString(html1, 'text/html');
        const metaFinal = extrairMetaProdutoDoc(doc1, { ...meta, url: resp1.url || urlInicial });
        const pag = extrairPaginacaoLivroDoc(doc1, resp1.url || urlInicial);
        const sec1 = extrairOfertasPorSecaoDoc(doc1);
        if (sec1.cert.length || sec1.outros.length) {
            registrar(sec1.cert);
            registrar(sec1.outros);
        } else {
            const cap = extrairOfertasDeDocumento(doc1, metaFinal);
            registrar(cap.ofertas.map((o) => ({ ...o, rar_norm: normalizarRaridadeJs(o.raridade) })));
        }
        paginasVisitadas.add('1:1');

        const precisaPaginar = opts.todasPaginas
            ? (pag.maxPageCert > 1 || pag.maxPageOutros > 1)
            : (alvosNorm.length > 0 && faltandoAlvos().length > 0 && (pag.maxPageCert > 1 || pag.maxPageOutros > 1));

        let extras = 0;
        if (precisaPaginar) {
            let pCert = pag.maxPageCert;
            let pOutros = pag.maxPageOutros;
            let certParar = pCert <= 1;
            let outrosParar = pOutros <= 1;
            let certAchouAlvo = false;
            let outrosAchouAlvo = false;

            while (extras < MAX_PAGINAS_EXTRA && (!certParar || !outrosParar)) {
                while (opts.estado && opts.estado.pausado && !opts.estado.cancelado) await sleep(400);
                if (opts.estado && opts.estado.cancelado) break;
                if (!opts.todasPaginas && faltandoAlvos().length === 0) break;

                const chave = `${pCert}:${pOutros}`;
                if (paginasVisitadas.has(chave)) break;
                paginasVisitadas.add(chave);

                if (opts.onProgresso) opts.onProgresso(`Pág. ${pCert}/${pag.maxPageCert} · ${pOutros}/${pag.maxPageOutros}`);
                await sleep(1200 + Math.floor(Math.random() * 1000));

                const respP = await fetch(montarUrlPaginadaLivro(pag.baseUrl, pCert, pOutros), { credentials: 'same-origin' });
                extras++;
                if (!respP.ok) break;
                const docP = new DOMParser().parseFromString(await respP.text(), 'text/html');
                const secP = extrairOfertasPorSecaoDoc(docP);
                const alvosAntes = new Set(faltandoAlvos());

                if (!certParar && secP.cert.length) {
                    registrar(secP.cert);
                    const temAlvoAqui = secP.cert.some((o) => alvosAntes.has(o.rar_norm));
                    if (temAlvoAqui) certAchouAlvo = true;
                    // Parada antecipada por fronteira: já achou o alvo e o topo da página é de outra raridade
                    if (!opts.todasPaginas && certAchouAlvo && !alvosAntes.has(secP.cert[0].rar_norm)) {
                        certParar = true;
                    }
                }
                if (!outrosParar && secP.outros.length) {
                    registrar(secP.outros);
                    const temAlvoAqui = secP.outros.some((o) => alvosAntes.has(o.rar_norm));
                    if (temAlvoAqui) outrosAchouAlvo = true;
                    if (!opts.todasPaginas && outrosAchouAlvo && !alvosAntes.has(secP.outros[0].rar_norm)) {
                        outrosParar = true;
                    }
                }

                if (pCert > 2) pCert--; else certParar = true;
                if (pOutros > 2) pOutros--; else outrosParar = true;
            }
        }

        return {
            schema: 'controle_ygo_livro_myp_v1',
            idproduto: String(metaFinal.idproduto || ''),
            codigo: String(metaFinal.codigo || ''),
            nome: String(metaFinal.nome || ''),
            jogo: String(metaFinal.jogo || 'YGO'),
            paginas_lidas: 1 + extras,
            ofertas: Array.from(todas.values()).map(({ key, rar_norm, ...resto }) => resto),
        };
    }

    function criarPainelProdutoLivro() {
        if (document.getElementById('myp-livro-panel')) return;
        const temPaginacao = !!document.querySelector('#lista-anuncio-lojistas-certificados ul.pagination, #lista-anuncio-demais-vendedores ul.pagination');
        const painel = document.createElement('div');
        painel.id = 'myp-livro-panel';
        painel.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:99999;background:#141a24;color:#f1f5f9;border:1px solid #0891b2;border-radius:10px;padding:12px 14px;box-shadow:0 10px 25px rgba(0,0,0,0.45);font-family:system-ui,-apple-system,sans-serif;font-size:12px;width:290px';
        painel.innerHTML = `
            <div style="font-weight:700;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;">
                <span>MYP Livro de Ofertas</span><span style="font-size:10px;color:#38bdf8;">v2.0.2</span>
            </div>
            <button id="btn-copiar-livro-myp" type="button" style="width:100%;padding:7px 8px;background:#0891b2;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;margin-bottom:6px;">Copiar Livro (Página Atual)</button>
            ${temPaginacao ? '<button id="btn-copiar-livro-todas-myp" type="button" style="width:100%;padding:6px 8px;background:#1d4ed8;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:600;font-size:11px;margin-bottom:6px;">Copiar Todas as Páginas</button>' : ''}
            <div id="status-myp-livro" style="color:#cbd5e1;font-size:11px;line-height:1.35;">Pronto para capturar ofertas desta carta.</div>
        `;
        document.body.appendChild(painel);
        const st = document.getElementById('status-myp-livro');
        const copiarPayload = async (payload) => {
            if (!payload.ofertas.length) {
                st.textContent = 'Nenhuma oferta encontrada nesta página.';
                return;
            }
            const jsonStr = JSON.stringify(payload, null, 2);
            try {
                await navigator.clipboard.writeText(jsonStr);
                st.textContent = `Copiado! ${payload.ofertas.length} oferta(s) de ${payload.nome || payload.idproduto}.`;
            } catch (_err) {
                abrirModalFallbackJson(jsonStr);
                st.textContent = 'Clipboard bloqueado; copie manualmente no modal.';
            }
        };
        document.getElementById('btn-copiar-livro-myp').addEventListener('click', async () => {
            const meta = extrairMetaProdutoDoc(document, { url: window.location.href });
            const payload = extrairOfertasDeDocumento(document, meta);
            await copiarPayload(payload);
        });
        const btnTodas = document.getElementById('btn-copiar-livro-todas-myp');
        if (btnTodas) {
            btnTodas.addEventListener('click', async () => {
                btnTodas.disabled = true;
                try {
                    const meta = extrairMetaProdutoDoc(document, { url: window.location.href });
                    const payload = await coletarOfertasComPaginacaoInteligente(window.location.href, meta, [], {
                        todasPaginas: true,
                        maxPaginasExtra: 20,
                        onProgresso: (msg) => { st.textContent = `Buscando ${msg}...`; },
                    });
                    await copiarPayload(payload);
                } finally {
                    btnTodas.disabled = false;
                }
            });
        }
    }

    async function processarFilaCotacaoLivro(file) {
        const texto = await file.text();
        let itens = [];
        let colecaoSlug = 'colecao';
        let meuApelido = '';

        if (file.name.toLowerCase().endsWith('.json') || texto.trim().startsWith('{')) {
            const obj = JSON.parse(texto);
            itens = Array.isArray(obj.itens) ? obj.itens : [];
            colecaoSlug = sanitizarNomeArquivo(obj.colecao_slug || obj.colecao_nome || 'colecao');
            meuApelido = normSemAcento(obj.meu_apelido_myp || '');
        } else {
            const parsed = parseCSV(texto);
            itens = parsed.registros || [];
        }
        if (!itens.length) {
            atualizarStatus('Fila vazia ou formato inválido.');
            return;
        }

        const btnPausa = document.getElementById('btn-pausar-livro-myp');
        const btnCancel = document.getElementById('btn-cancelar-livro-myp');
        filaLivroEstado.ativo = true;
        filaLivroEstado.pausado = false;
        filaLivroEstado.cancelado = false;
        if (btnPausa) { btnPausa.style.display = 'inline-block'; btnPausa.textContent = 'Pausar'; }
        if (btnCancel) btnCancel.style.display = 'inline-block';

        const linhasCSV = ['idproduto;codigo;nome;raridade;qualidade;idioma;quantidade;preco;vendedor'];
        let totalOfertas = 0;
        let processadas = 0;

        for (let i = 0; i < itens.length; i++) {
            while (filaLivroEstado.pausado && !filaLivroEstado.cancelado) {
                atualizarStatus(`Pausado (${i}/${itens.length}).`);
                await sleep(400);
            }
            if (filaLivroEstado.cancelado) break;

            const it = itens[i];
            const url = it.url || `https://mypcards.com/${(it.jogo || 'YGO') === 'PKM' ? 'pokemon' : 'yugioh'}/produto/${it.idproduto}`;
            atualizarStatus(`Cotando ${i + 1}/${itens.length}: ${it.nome || it.idproduto}...`);
            try {
                const cap = await coletarOfertasComPaginacaoInteligente(url, it, it.raridades_alvo || [], {
                    estado: filaLivroEstado,
                    maxPaginasExtra: 12,
                    onProgresso: (msg) => atualizarStatus(`Cotando ${i + 1}/${itens.length}: ${it.nome || it.idproduto} (${msg})...`),
                });
                for (const oferta of cap.ofertas) {
                    if (meuApelido && oferta.vendedor && normSemAcento(oferta.vendedor) === meuApelido) continue;
                    const precoCsv = (oferta.preco_centavos / 100).toFixed(2).replace('.', ',');
                    linhasCSV.push([
                        escaparCSV(cap.idproduto || it.idproduto),
                        escaparCSV(cap.codigo || it.codigo),
                        escaparCSV(cap.nome || it.nome),
                        escaparCSV(oferta.raridade),
                        escaparCSV(oferta.qualidade),
                        escaparCSV(oferta.idioma),
                        escaparCSV(oferta.quantidade),
                        escaparCSV(precoCsv),
                        escaparCSV(oferta.vendedor),
                    ].join(';'));
                    totalOfertas++;
                }
                processadas++;
            } catch (_err) {
                // ignora falha pontual e continua fila
            }
            if (i < itens.length - 1 && !filaLivroEstado.cancelado) {
                const espera = 1500 + Math.floor(Math.random() * 1300);
                await sleep(espera);
            }
        }

        filaLivroEstado.ativo = false;
        if (btnPausa) btnPausa.style.display = 'none';
        if (btnCancel) btnCancel.style.display = 'none';

        if (totalOfertas > 0) {
            const arq = `mypcards_${colecaoSlug}_livro_${obterDataLocal()}.csv`;
            baixarArquivoCSV(arq, linhasCSV);
            atualizarStatus(`Concluído! ${processadas}/${itens.length} carta(s), ${totalOfertas} oferta(s). CSV baixado.`);
        } else {
            atualizarStatus(`Concluído (${processadas}/${itens.length}), mas nenhuma oferta extraída.`);
        }
    }

    function inicializar() {
        const pedidoArticle = document.querySelector('article#pedido-view');
        if (pedidoArticle) {
            criarPainelPedido(pedidoArticle);
            return;
        }
        if (ehPaginaProdutoMyp()) {
            criarPainelProdutoLivro();
            return;
        }
        if (document.querySelector('.detail-grid .row')) {
            criarPainel();
        } else {
            criarPainel();
        }
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', inicializar);
    else inicializar();
})();