# Controle YGO + MYP

Sistema local-first de gestão de estoque, precificação, vendas, reservas, envios e controle financeiro para lojas/vendedores de **Yu-Gi-Oh!** e **Pokémon TCG** (`YGO` + `PKM`), com integração assistida ao **MYP Cards**, **Yugipedia**, **LigaYugioh** e **Melhor Envio v2**.

---

## Stack e Arquitetura

- **Backend:** Python 3.12 + FastAPI + Uvicorn + SQLite nativo (`sqlite3`)
- **Frontend:** HTML5 + CSS3 + JavaScript puro (ES Modules nativos em `static/js/`), dark mode, **100% offline** (sem Node/npm/build ou CDNs externos)
- **Precisão financeira:** todos os valores monetários são armazenados e calculados como inteiros em centavos (`*_centavos`)
- **Userscripts (Tampermonkey):**
  - `userscripts/myp_assistido.user.js` (v1.9.1) — exportação de catálogo/estoque, envio assistido de CSV, log de confirmação e captura de pedidos MYP (incluindo endereço/CPF)
  - `userscripts/yugipedia_export.user.js` (v1.1) — exportação de checklist e raridades da Yugipedia

---

## Estrutura do Projeto

```text
controle-ygo/
├── app.py                  # Entrada FastAPI, lifespan (init_db + backup diário) e rotas de backup
├── database.py             # Schema SQLite, migrações seguras e helpers de normalização
├── schemas.py              # Modelos Pydantic de entrada/saída
├── routers/                # Rotas FastAPI divididas por domínio
│   ├── clientes.py
│   ├── colecoes.py
│   ├── envios.py
│   ├── estoque.py
│   ├── estoque_lote.py
│   ├── financeiro.py
│   ├── importacao.py
│   ├── reservas.py
│   └── vendas.py
├── services/               # Regras de negócio e integrações
│   ├── backup.py
│   ├── classificador_pastas.py
│   ├── compras.py
│   ├── dashboard_insights.py
│   ├── decklist_match.py
│   ├── lote_estoque.py
│   ├── melhor_envio.py
│   ├── myp_diff.py
│   ├── pedido_myp.py
│   ├── picking.py
│   ├── precificacao.py
│   ├── radar_precos.py
│   ├── relatorio_mensal.py
│   └── yugipedia_match.py
├── static/                 # Interface web estática (index.html, styles.css e js/*.js)
├── userscripts/            # Scripts Tampermonkey para MYP Cards e Yugipedia
├── scripts/                # Automação de verificação e geração de contexto
├── tests/                  # Suíte pytest (testes unitários e de integração)
├── docs/                   # Documentação viva (BACKLOG.md, HANDOFF.md, SYMBOLS.md, CONTRATOS_CSV.md)
├── iniciar.bat             # Inicialização rápida no Windows (cria .venv se necessário e abre o navegador)
├── requirements.txt        # Dependências de runtime
└── requirements-dev.txt    # Dependências de desenvolvimento/testes (pytest, httpx)
```

---

## Funcionalidades Principais

- **Importação e Reconciliação:**
  - Upload único ou em lote (`POST /api/importar/lote`) de CSVs do MYP (Catálogo, Opções, Estoque e Log de Confirmação) e da Yugipedia.
  - Suporte multi-jogo (`YGO` e `PKM`) com autodetecção e mapeamento de raridades/variantes (`P1` / `Extended Art`, `fantasma_myp`).
- **Estoque e Precificação:**
  - Grade paginada com edição inline (Read-View click-to-edit), filtros facetados, visões salvas e atalhos de teclado.
  - Preset de Sessão (`0 → N`) para entrada rápida de caixas/latas, Edição em Lote com Dry-Run e Undo 1 passo (`lote_undo_snapshot`), e Auto-Classificador determinístico de pastas.
  - Variantes duais com desempate automático (`+R$ 0,01`), mesclagem de duplicadas, Radar de Defasagem de Preços e atalho assistido para consulta na LigaYugioh.
- **Vendas, Reservas e Envios:**
  - PDV em 2 colunas, importação de Pedido MYP em 1 clique, histórico filtrável, exportação CSV e resumo para WhatsApp.
  - Casador de Lista / Decklist (`.txt` / `.ydk` / PTCGL) com separação entre disponíveis e faltantes.
  - Reservas com validade, prorrogação, edição de itens e conversão em venda.
  - Picking List ordenada (`Pasta → Coleção → Código`) e comprovante com layout para `A4` e bobina térmica `80mm`.
  - Integração **Melhor Envio v2** (cotação, envio ao carrinho com Declaração de Conteúdo e consulta de rastreio).
- **Financeiro, Dashboard e Segurança:**
  - Compras Pai/Filho com rateio exato de frete/desconto em centavos, Despesas operacionais, ROI por coleção e Relatório Mensal Consolidado (MEI) com exportação CSV e impressão.
  - Dashboard acionável com Fila de Ação, Concentração de Capital, Aging de estoque e gráficos SVG inline.
  - Backup automático diário rotativo (`backups/auto_estoque_ygo_*.db`, até 14 snapshots) e download/criação manual pela interface.

---

## Como Executar

### Opção 1 — Atalho no Windows

Execute o arquivo `iniciar.bat`. Ele cria o ambiente virtual `.venv` (caso ainda não exista), instala `requirements.txt`, abre `http://127.0.0.1:8000` no navegador e inicia o servidor.

### Opção 2 — Manual (Terminal)

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\uvicorn app:app --host 127.0.0.1 --port 8000
```

Acesse `http://127.0.0.1:8000`.

---

## Testes e Validação

Instale as dependências de desenvolvimento e execute o script oficial de verificação:

```powershell
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe .\scripts\verify_ygo.py
```

O `verify_ygo.py` valida sintaxe Python, sintaxe JS (quando Node está disponível), auditoria de handlers inline / ES Modules / IDs HTML, executa toda a suíte `pytest` e regenera `docs/SYMBOLS.md`.

---

## Privacidade e Versionamento

O `.gitignore` bloqueia automaticamente arquivos sensíveis e dados operacionais reais da loja:
- Bancos SQLite (`*.db`, `*.db-journal`, `*.db-wal`, `*.db-shm`) e `backups/`
- Planilhas/CSVs operacionais (`*.csv`, exceto `tests/fixtures/*.csv`)
- Bundles temporários (`notebooklm_bundle/`) e variáveis de ambiente (`.env`)
