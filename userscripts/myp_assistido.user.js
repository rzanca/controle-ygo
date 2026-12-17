// ==UserScript==
// @name         MYP Cards - Cadastro Múltiplo Assistido
// @namespace    https://mypcards.com/
// @version      1.9.1
// @description  Exporta catálogo, opções e estoque; importa CSV com trava anti-sobrescrita, suporte a zerar estoque, Log de Confirmação CSV e exportação de Pedido de Venda (JSON) para o Controle YGO.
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
                <span>MYP Cadastro Assistido <span style="font-size:10px;padding:1px 5px;border-radius:4px;background:${badgeCor};margin-left:4px;">${jogo}</span></span><span style="font-size:10px;color:#94a3b8;">v1.9.1</span>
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
                <span>MYP Pedido Assistido <span style="font-size:10px;padding:1px 5px;border-radius:4px;background:${badgeCor};margin-left:4px;">${jogo}</span></span><span style="font-size:10px;color:#94a3b8;">v1.9.1</span>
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

    function inicializar() {
        const pedidoArticle = document.querySelector('article#pedido-view');
        if (pedidoArticle) {
            criarPainelPedido(pedidoArticle);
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