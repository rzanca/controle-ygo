# Especificação de Evolução V3 — Controle YGO + MYP
_Documento técnico de referência (UX, Lote, Filtros e Dashboard) alinhado à arquitetura real do repositório._

---

## 1. Stack, Estrutura Real e Invariantes (Inegociáveis)

- **Stack 100% offline:** Python 3.12 + FastAPI + SQLite nativo (`sqlite3`) + HTML/CSS/JS puro (ES Modules nativos). **Zero React/Vue/Tailwind, zero Node/npm/build, zero CDN/bibliotecas externas.**
- **Escala alvo:** 1.000 a 6.000+ itens ativos (média +100/mês com picos de 500 cartas por abertura de caixa/lote), mantendo fluidez na visão global.
- **Estrutura real de diretórios (NUNCA criar pasta `app/` paralela):**
  - Raiz: `app.py`, `database.py`, `schemas.py`
  - Backend: `routers/` (`colecoes.py`, `importacao.py`, `estoque.py`, `clientes.py`, `vendas.py`, `financeiro.py`, `reservas.py`) e `services/` (`myp_diff.py`, `yugipedia_match.py`, `precificacao.py`, `backup.py`, `relatorio_mensal.py`, `radar_precos.py`, `pedido_myp.py`, `decklist_match.py`, `picking.py`)
  - Frontend: `static/index.html`, `static/styles.css`, `static/js/*.js`
  - Testes: `tests/*.py` (sempre via fixture `client` em `tmp_path` isolado, nunca tocando `estoque_ygo.db`)
- **Tabelas SQLite reais:** `colecoes`, `catalogo_cartas`, `estoque_itens`, `clientes`, `vendas`, `venda_itens`, `compras_lotes`, `despesas_operacionais`, `sync_logs`, `reservas`, `reserva_itens`.
- **Invariantes de domínio:**
  1. **Dinheiro:** todo valor monetário é inteiro em centavos (`*_centavos`); cálculos percentuais e arredondamentos usam `Decimal` com `ROUND_HALF_UP` centralizados em `services/precificacao.py` (piso padrão configurável: `50` centavos = R$ 0,50).
  2. **Regra crítica de sincronização MYP:**
     - Alterar **somente** `observacao` (pasta/caixa/dano físico) **NÃO** altera `sincronizado_myp`.
     - Alterar `idioma`, `qualidade`, `raridade`, `status`, `quantidade` ou `preco_venda_centavos` **DEVE** marcar `sincronizado_myp = 0`.
  3. **Limite de modularidade:** manter cada módulo Python/JS em torno de **150–350 linhas** (extrair módulos dedicados em `static/js/estoque_*.js` em vez de inflar `static/js/estoque.js`).
  4. **Contratos preservados:** `GET /api/estoque/pastas` continua retornando `list[str]`; rotas `/api/*` e contratos em `docs/CONTRATOS_CSV.md` permanecem retrocompatíveis.
  5. **Auditoria de handlers:** qualquer função usada em atributo inline (`onclick`/`onchange`/`oninput`) deve ser registrada em `window` dentro de `static/js/main.js` (preferindo **delegação de eventos** nas linhas da tabela).

---

## 2. O que já existe (NÃO duplicar nem reimplementar)

| Recurso | Já entregue em | Onde vive hoje |
| :--- | :--- | :--- |
| Largura fluida (`1680px`), badges na navbar, drag-and-drop CSV, atalhos `/` e `Esc`, `<datalist>` de pastas | `YGO-05` | `static/styles.css`, `static/js/main.js`, `routers/estoque.py` (`/api/estoque/pastas`), `routers/financeiro.py` (`/api/resumo-badges`) |
| Visão global ("Todas as coleções") + Radar de Defasagem (`-10%` / `+30%`) + Reprecificação seletiva | `YGO-06` | `routers/estoque.py`, `services/radar_precos.py`, `static/js/radar_precos.js` |
| Casador de Lista / Decklist + Orçamento WhatsApp | `YGO-07` | `services/decklist_match.py`, `static/js/decklist.js` |
| Reservas com trava visual (`qtd_reservada`, `qtd_disponivel_visual`) | `YGO-08` | `routers/reservas.py`, `static/js/reservas.js` |
| Picking List ordenada (`Pasta → Coleção → Código`) + Comprovante A4 / 80mm | `YGO-09` | `services/picking.py`, `static/js/picking.js` |
| Importador de Pedido MYP em 1 clique (`myp_assistido.user.js` v1.7) | `YGO-10` | `services/pedido_myp.py`, `routers/vendas.py` |
| Importação em lote de múltiplos CSVs + correção `P1` / fantasmas (`WISU`) | `YGO-11` | `routers/importacao.py`, `services/yugipedia_match.py` |

---

## 3. Resumo Executivo de Decisões Técnicas

| Problema real | Padrão escolhido | Por que encaixa em Vanilla JS + SQLite | O que NÃO fazer |
| :--- | :--- | :--- | :--- |
| Travamento ao renderizar 1.000–6.000 linhas com `<select>` em cada célula | **Paginação local (50/100/200) + Delegação de eventos + Read-View** (monta `<select>`/`<input>` só na célula em edição) | Reduz o DOM em ~90% sem bibliotecas e mantém busca/ordenação em <15 ms | Virtualização manual com cálculo de altura ou `content-visibility: auto` em `<tr>` (não tem efeito em linhas de tabela) |
| Entrada lenta de 100–500 cartas (editar 4 campos por linha) | **Preset de Sessão (`0 → N`)** retrátil no topo do Estoque | Aplica `Idioma`, `Qualidade`, `Status`, `Pasta` e preço sugerido apenas quando a carta sai de `0` para `>= 1` | Sobrescrever silenciosamente cartas que já têm estoque (`qtd >= 1`) |
| Risco de corromper dezenas de cartas em edição em massa | **Barra Flutuante + `Shift+Clique` + Dry-Run + Undo (1 passo)** em tabela singleton SQLite com `BEGIN IMMEDIATE` | Preview exato de quantos itens ficarão `Pend.` no MYP + rollback seguro em 1 clique | Histórico infinito de auditoria ou aplicar lote direto sem mostrar impacto no `sincronizado_myp` |
| Filtros espalhados poluindo o topo da tela | **Progressive Disclosure:** barra principal + painel retrátil de facetas + chips removíveis + 6 Visões Salvas | Resolve triagem diária em 1 clique e persiste presets do usuário em `localStorage` | Empilhar 12 dropdowns permanentes acima da tabela |
| Regras de pasta complexas para manter | **Auto-Classificador Determinístico** com 5 regras editáveis (usando raridades reais do MYP e `{SET}` via prefixo do código) | Classifica centenas de cartas sem pasta sob demanda, gravando via pipeline de lote com Undo | Usar siglas inglesas (`QCSR`/`CR`) que não batem com o banco MYP ou construir um editor AST/JSON pesado |
| Dashboard decorativa ou aging enganoso | **Fila de Ação clicável + Concentração de Capital + Aging via `entrada_estoque_em` + 2 SVGs inline em `<details>`** | Todo alerta leva direto ao filtro correspondente; gráficos ficam recolhidos por padrão | Adicionar Chart.js/CDN ou usar `atualizado_em` para Aging (edição de pasta zeraria o relógio) |

---

## 4. Taxonomia Física Recomendada (Campo `observacao`)

Padrão curto para facilitar tanto o `<datalist>` quanto a ordenação da Picking List (`YGO-09`):

- **`P1`, `P2`, ...** — Pastas de alto valor / jogáveis (ex.: cartas >= R$ 20 ou staples).
- **`FOIL`** — Pasta dedicada a raridades premium/colecionáveis (`Collector's Rare`, `Quarter Century Secret Rare`, `Starlight Rare`, `Ultimate Rare`, `Ghost Rare`).
- **`CX-<SET>`** — Caixas organizadas por coleção usando o prefixo do código da carta (ex.: `CX-WISU`, `CX-MP24`, `CX-MAMS`).
- **`BLK`** — Caixa de bulk (cartas de baixo valor, ex.: <= R$ 2,00).
- **Sufixo opcional de dano/nota:** separar com ` | ` (ex.: `P1 | borda leve`), mantendo o prefixo da pasta consistente para ordenação.

---

## 5. Roadmap Priorizado (`YGO-12` a `YGO-18`)

### YGO-12 — Motor da Grade de Estoque + Micro-ergonomia
**Objetivo:** preparar a tabela de `Estoque & Preços` para escalar até 6.000+ linhas com fluidez, reduzir o tamanho de `static/js/estoque.js` e melhorar o feedback visual de edição.

- **Arquivos-alvo:** novo `static/js/estoque_grid.js`, `static/js/estoque.js`, `static/js/state.js`, `static/styles.css`, `static/index.html`.
- **Especificação:**
  1. **Paginação local:** seletor `50 / 100 / 200` linhas por página (padrão `100`, persistido em `localStorage`), controles `Anterior / Próxima` e contador `"Mostrando 1–100 de 1.420 (filtrados)"`. Ao alterar busca/filtros, voltar à página 1.
  2. **Delegação de eventos:** substituir listeners inline por linha (`onclick`/`onchange` repetidos) por 1 único bloco de listeners delegados no `<tbody>` via `data-action` e `data-id`.
  3. **Read-View nas colunas de baixa frequência (`Idioma`, `Qualidade`, `Raridade`, `Status`):** renderizar como texto/badge compacto; ao clicar na célula, montar o `<select>` sob demanda com as opções da coleção e restaurar para texto no `change`/`blur`/`Escape`. Manter `Qtd` (`-`/`+`), `Seu Preço` e `Observação` com acesso rápido em 1 clique.
  4. **Micro-ergonomia:** `inputmode="decimal"` em campos de preço, `inputmode="numeric"` em quantidades, tecla `Enter` no preço/observação salvando e avançando para a mesma coluna na linha seguinte, `Esc` cancelando edição local e **pulso verde discreto na célula salva** (classe CSS `.cell-saved-ok` de ~900ms, evitando spam de toast em edições rápidas).
- **Critérios de aceitação:**
  - `static/js/estoque.js` + `static/js/estoque_grid.js` cada um abaixo de ~350 linhas.
  - Edição de quantidade, preço, pasta e atributos funciona tanto em coleção única quanto em `Todas as coleções`, preservando o aviso de fantasma (`YGO-11`) e badge `Res: X` (`YGO-08`).
  - `verify_ygo.ps1` verde (zero quebra nos testes existentes).

---

### YGO-13 — Preset de Sessão (Entrada Rápida `0 → N`)
**Objetivo:** eliminar a edição repetitiva de 4 campos por carta ao dar entrada em 100–500 cartas de caixas/latas abertas.

- **Arquivos-alvo:** `static/index.html`, `static/js/estoque.js`, `static/js/estoque_grid.js`, `static/js/state.js`, `routers/estoque.py`, `schemas.py`, `tests/test_core.py` (ou `tests/test_lote_estoque.py`).
- **Wireframe (faixa retrátil acima da tabela):**
```text
[⚡ Modo Entrada Rápida: ON]  Idioma:[PT ▾]  Qual:[NM ▾]  Status:[Vender ▾]  Pasta:[CX-WISU    ]  [✓] Sugerir Mín MYP  [Limpar]
```
- **Regra de negócio crítica:**
  - O preset **só atua na transição `quantidade: 0 → > 0`** (ao clicar `+` ou digitar `> 0` numa linha zerada).
  - Cartas que já possuíam `quantidade >= 1` **nunca** têm idioma, qualidade, pasta ou preço sobrescritos pelo preset.
  - Se a opção `Sugerir Mín MYP` estiver marcada e a carta estiver sem preço (`preco_venda_centavos` nulo/0) e tiver `min_preco_centavos > 0`, preenche automaticamente respeitando o piso configurado (padrão `50` centavos).
  - Estado do preset fica em `sessionStorage` (persiste durante a sessão de trabalho, limpa ao fechar o navegador para evitar esquecer ligado no dia seguinte).
  - `PATCH /api/estoque/{id}` já aceita múltiplos campos numa única requisição (enviar o payload consolidado em 1 único `PATCH` na transição `0 → 1` para evitar 4 chamadas HTTP por carta).
- **Testes `pytest`:** validar `PATCH /api/estoque/{id}` recebendo transição `0 → 2` com `idioma`, `qualidade`, `observacao` e `preco_venda_centavos` juntos, marcando `sincronizado_myp = 0` e gravando `entrada_estoque_em` (se já migrado).

---

### YGO-14 — Filtros Facetados Retráteis, Chips e Visões Salvas
**Objetivo:** localizar qualquer recorte do estoque em 1 clique sem poluir o topo da tela.

- **Arquivos-alvo:** novo `static/js/estoque_filtros.js`, `static/index.html`, `static/styles.css`, `static/js/estoque.js`, `static/js/state.js`, `static/js/main.js`.
- **Wireframe:**
```text
Visões: [Tudo] [Pend. MYP] [Sem Preço] [Sem Pasta] [Bulk <=R$2] [Alto >=R$30] [+ Salvar]
[🔎 Buscar nome/código/pasta... ] [Filtros (3) ▾]  [Coleção: Todas ▾]
Chips ativos: [Pasta: Sem pasta ×] [Preço >= R$ 20 ×] [Só em estoque ×]  [Limpar tudo]
```
- **Especificação:**
  1. **6 Visões Salvas nativas (1 clique):** `Tudo`, `Pendentes MYP`, `Sem Preço`, `Sem Pasta` (`qtd > 0` e `observacao` vazia), `Bulk (<= R$ 2,00)` e `Alto Valor (>= R$ 30,00)`.
  2. **Visões customizadas do usuário:** botão `+ Salvar visão` salva o conjunto atual de filtros no `localStorage` sob chave versionada (`ygo_filtros_presets_v1`) com opção de remover.
  3. **Painel retrátil de facetas (`Filtros ▾`):** Pasta/Local (dropdown com valores reais + `Sem pasta`), Raridade, Idioma, Qualidade, Faixa de preço (`Mín` / `Máx` em R$), Status de Sync (`Todos`/`Pendentes`/`Sincronizados`), Reservadas (`YGO-08`) e `Ocultar 0 ofertas MYP` (`YGO-11`).
  4. **Chips removíveis:** cada filtro ativo gera um chip clicável para remoção individual + botão `Limpar tudo`.
  5. **Deep-link por hash / ação interna:** permitir que alertas da Dashboard (`YGO-17`) abram a aba Estoque já aplicando uma visão/filtro específico (ex.: `abrirEstoqueComPreset('sem_pasta')`).

---

### YGO-15 — Edição em Lote Contextual (Barra Flutuante + `Shift+Clique` + Dry-Run + Undo 1 Passo)
**Objetivo:** alterar pasta, atributos, quantidade ou preço de dezenas/centenas de cartas de uma vez com segurança contra erros e controle exato de `sincronizado_myp`.

- **Schema SQLite (`database.py` — idempotente):**
  ```sql
  CREATE TABLE IF NOT EXISTS lote_undo_snapshot (
      id INTEGER PRIMARY KEY CHECK (id = 1),
      criado_em TEXT NOT NULL,
      descricao TEXT NOT NULL,
      payload_json TEXT NOT NULL
  );
  ```
- **Backend (`services/lote_estoque.py`, `services/precificacao.py`, `schemas.py`, `routers/estoque.py`):**
  - Centralizar o cálculo monetário em `services/precificacao.py` (`calcular_preco_centavos` com `Decimal(..., ROUND_HALF_UP)`), reutilizado por precificação da coleção, Radar (`YGO-06`) e Lote.
  - `POST /api/estoque/lote/preview` e `POST /api/estoque/lote/aplicar` (payload `LoteEstoqueIn`: `itens_ids`, `alteracoes` opcionais: `observacao`, `modo_observacao` (`substituir`|`anexar`|`limpar`), `idioma`, `qualidade`, `status`, `quantidade_modo` (`definir`|`somar`|`zerar`), `quantidade_valor`, `reprecificar` opcional):
    - **Política estrita de sync:** calcula antes quais itens mudam apenas `observacao` (`sincronizado_myp` **intacto**) vs. quais mudam campos comerciais (`sincronizado_myp = 0`).
    - **Dry-Run (`preview`):** retorna `total_afetados`, `total_sem_mudanca`, `ficarao_pendentes_myp`, `mantem_sync_myp` e amostra das primeiras 10 mudanças (antes → depois).
    - **Execução (`aplicar`):** dentro de transação `BEGIN IMMEDIATE`, serializa os valores anteriores de todos os `estoque_itens` afetados (incluindo `sincronizado_myp` e `observacao`) em `lote_undo_snapshot` (substituindo o snapshot anterior) e aplica os `UPDATE`s.
  - `GET /api/estoque/lote/ultimo-undo`: retorna metadados do último snapshot disponível (para exibir o botão `Desfazer último lote`).
  - `POST /api/estoque/lote/desfazer`: restaura os campos originais de todos os itens do snapshot dentro de `BEGIN IMMEDIATE` e remove a linha de `lote_undo_snapshot`.
- **Frontend (`static/js/estoque_lote.js`, `static/js/estoque_grid.js`, `static/styles.css`):**
  - Coluna de checkbox na grade com suporte a **`Shift + Clique`** (seleção contínua em faixa na página/lista filtrada) + banner *"100 itens selecionados nesta página. Selecionar todos os 340 filtrados?"*.
  - **Barra flutuante inferior** (visível somente quando `selecionados.size > 0`):
```text
[✓ 42 selecionados]  [Pasta] [Atributos] [Quantidade] [Reprecificar]  [Desmarcar]
```
  - Modal de confirmação mostrando o resumo do Dry-Run antes de aplicar; após aplicar, exibe toast/banner com botão **`Desfazer`** chamando `POST /api/estoque/lote/desfazer`.
- **Testes `pytest` (`tests/test_lote_estoque.py`):**
  - Alterar **somente** `observacao` em lote preserva `sincronizado_myp = 1`.
  - Alterar `qualidade` ou `preco_venda_centavos` em lote marca `sincronizado_myp = 0`.
  - `preview` não grava no banco e reporta contadores exatos.
  - `desfazer` restaura valores antigos **e** o estado anterior de `sincronizado_myp`; chamar `desfazer` 2x retorna `404`/`400` limpo.
  - Cálculos de reprecificação em lote validam centavos exatos via `Decimal`.

---

### YGO-16 — Auto-Classificador Determinístico de Pastas
**Objetivo:** sugerir e aplicar automaticamente pastas/caixas para cartas sem localização (ex.: pós-abertura de caixa) usando as **raridades reais do MYP** e o prefixo do código da carta (`{SET}`), reutilizando o pipeline reversível de `YGO-15`.

- **Schema SQLite (`database.py`):** tabela leve de configuração `app_config (chave TEXT PRIMARY KEY, valor_json TEXT NOT NULL, atualizado_em TEXT NOT NULL)` para persistir as regras do classificador sem proliferar tabelas de CRUD.
- **Regras padrão (editáveis em modal/painel compacto, avaliadas em ordem de prioridade — primeira regra que casar vence):**
  1. **Raridade Premium Foil:** `raridade` contém qualquer termo da lista real MYP (`Quarter Century`, `Collector's Rare`, `Starlight`, `Ghost`, `Ultimate`, `Platinum Secret`, `Prismatic`) → **`FOIL`**
  2. **Alto Valor:** `preco_venda_centavos >= 2000` (R$ 20,00) → **`P1`**
  3. **Bulk:** `preco_venda_centavos > 0` e `preco_venda_centavos <= 200` (R$ 2,00) → **`BLK`**
  4. **Padrão por Coleção (`{SET}`):** extrai prefixo do `catalogo_cartas.codigo` antes do hífen (removendo `yugioh_`, ex.: `yugioh_wisu-en001` → `WISU`) → **`CX-{SET}`**
- **Backend (`services/classificador_pastas.py`, `routers/estoque.py`):**
  - `GET /api/estoque/classificador/regras` e `PUT /api/estoque/classificador/regras` (salva/carrega `app_config['regras_pastas_v1']` com defaults).
  - `POST /api/estoque/classificador/simular` (filtros: `colecao_id` opcional, `apenas_sem_pasta: bool = True`, `apenas_em_estoque: bool = True`): devolve lista agrupada por pasta sugerida com contagem e itens.
  - Aplicação usa o mesmo mecanismo de `lote_undo_snapshot` (preservando `sincronizado_myp` intacto e permitindo `Desfazer` em 1 clique).
- **Testes `pytest` (`tests/test_lote_estoque.py`):**
  - Testar casamento com nomes reais MYP (`Collector's Rare`, `Quarter Century Secret Rare`, `Super Rara`), extração de `{SET}` de `yugioh_wisu-en001` -> `CX-WISU`, prioridade entre regras, proteção de `apenas_sem_pasta=True` e `sincronizado_myp` inalterado após aplicar.

---

### YGO-17 — Dashboard Acionável + Aging Real + 2 Gráficos SVG Opcionais
**Objetivo:** transformar a Dashboard em painel de decisão matinal (alertas clicáveis + saúde de capital) com gráficos simples estritamente opcionais e recolhidos por padrão.

- **Migração segura SQLite (`database.py`):**
  - Adicionar coluna `entrada_estoque_em TEXT DEFAULT ''` em `estoque_itens` (via `ALTER TABLE` idempotente).
  - Backfill único na migração: para itens existentes com `quantidade > 0` e `entrada_estoque_em = ''`, preencher com `COALESCE(atualizado_em, '')`.
  - Em `routers/estoque.py`, `routers/importacao.py` e `services/lote_estoque.py`: preencher `entrada_estoque_em = agora_iso()` sempre que um item transitar de `quantidade == 0` para `quantidade > 0` (e não alterar quando apenas `observacao` ou preço mudar).
- **Backend (`services/dashboard_insights.py`, `routers/financeiro.py`):**
  - Estender `GET /api/dashboard` (mantendo 100% das chaves atuais para retrocompatibilidade) ou criar `GET /api/dashboard/insights` retornando:
    1. **Fila de Ação (`alertas`):** contadores para `sem_preco`, `sem_pasta` (`qtd > 0` e `observacao == ''`), `radar_abaixo` (itens `<= -10%` do Mín MYP), `reservas_vencidas`, e `colecoes_cotacao_antiga` (coleções com estoque ativo cuja última importação de catálogo foi há `> 30 dias`).
    2. **Concentração de Capital por Faixa:** 4 faixas (`<= R$ 2`, `R$ 2,01–R$ 10`, `R$ 10,01–R$ 30`, `> R$ 30`) com `qtd_unidades`, `valor_total_centavos` e `pct_capital`.
    3. **Aging de Estoque:** itens com `qtd > 0` agrupados em `0–30d`, `31–90d`, `90d+`, calculando idade a partir de `COALESCE(MAX(vendas.data), entrada_estoque_em, atualizado_em)`.
    4. **Série Mensal (últimos 6 meses):** `[{mes, faturamento_bruto_centavos, saidas_centavos, liquido_caixa_centavos}]` para o gráfico opcional.
- **Frontend (`static/js/dashboard.js`, novo `static/js/svg_charts.js`, `static/styles.css`):**
  - Bloco compacto **Fila de Ação** no topo da Dashboard (só mostra alertas com valor > 0; cada badge leva direto para a aba/preset correspondente).
  - Seção recolhível `<details id="dash-graficos-opt">` (**"Mostrar gráficos básicos"** — fechada por padrão, preferência salva em `localStorage`) contendo no máximo **2 SVGs inline puros** (~60 linhas em `svg_charts.js`, sem bibliotecas):
    1. Barras agrupadas (últimos 6 meses): *Faturamento Bruto vs. Saídas (Compras + Despesas)*.
    2. Barra horizontal empilhada: *Capital em Estoque por Faixa de Preço*.
  - Em `@media print`: manter a seção de gráficos oculta no Relatório MEI (`YGO-02`) para preservar a impressão limpa em A4.
- **Testes `pytest` (`tests/test_vendas_caixa.py`):**
  - Testar `entrada_estoque_em` preenchido na transição `0 → 2` e **inalterado** ao editar `observacao`.
  - Testar `GET /api/dashboard/insights`: contadores da Fila de Ação, soma exata das 4 faixas de capital em centavos, bucket `90d+` no Aging e série de 6 meses.

---

### YGO-18 (Opcional / Baixa Prioridade) — Paleta de Comandos `Ctrl+K`
**Objetivo:** navegação instantânea por teclado quando o volume de abas, coleções e clientes crescer.

- **Implementação enxuta:** elemento HTML nativo `<dialog id="cmd-palette">` (~120 linhas em `static/js/command_palette.js`) aberto por `Ctrl+K`, pesquisando no cache local de abas, coleções, visões salvas e rotas rápidas (`Nova Venda`, `Colar Pedido MYP`, `Relatório MEI`), com busca em `/api/estoque/busca` apenas quando o usuário digitar 3+ caracteres. Só implementar após `YGO-12`–`YGO-17` estabilizados.