# Contratos de CSV — Controle YGO <-> Violentmonkey

Todos os CSVs usam separador `;`, encoding `UTF-8 com BOM (\ufeff)` e preço com vírgula decimal (`12,50`).
Também é suportada a importação em lote via `POST /api/importar/lote` (`files`), com ordenação automática `CATALOGO -> OPCOES -> YUGIPEDIA -> ESTOQUE -> SYNC_LOG` e propagação do `colecao_id`.

## 1. Catálogo da Coleção (MYP v1.6 -> App)
- **Arquivo:** `mypcards_<colecao>_<YYYY-MM-DD>.csv`
- **Detecção:** cabeçalho contém `idproduto`, `codigo`, `nome` (sem `idestoque`/`quantidade_cadastrada`).
- **Colunas:** `idproduto;codigo;nome;qtd_mercado;min_preco;med_preco;idioma;qualidade;raridade;status;quantidade;preco`
- **Regra:** atualiza cotações (`min_preco`, `med_preco`, `qtd_mercado`) sem sobrescrever quantidades ou preços locais.

## 2. Opções de Dropdown (MYP v1.6 -> App)
- **Arquivo:** `mypcards_<colecao>_opcoes_<YYYY-MM-DD>.csv`
- **Detecção:** contém `idiomas`, `qualidades`, `raridades`.
- **Colunas:** `idiomas;qualidades;raridades;status`

## 3. Estoque Cadastrado (MYP v1.6 -> App)
- **Arquivo:** `mypcards_<colecao>_estoque_<YYYY-MM-DD>.csv`
- **Detecção:** contém `quantidade_cadastrada` ou `idestoque`.
- **Colunas:** `idestoque;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade_cadastrada;preco_cadastrado;min_preco_tela;med_preco_tela`
- **Regra:** gera `ESTOQUE_DIFF` com match em 4 níveis (nunca troca variantes quando `idestoque` muda).

## 4. Raridades e Variantes (Yugipedia v1.1 -> App)
- **Arquivo:** `yugipedia_<set>_<YYYY-MM-DD>.csv`
- **Detecção:** contém `yugipedia_card_number` (ou `card number` + `rarity`).
- **Colunas:** `yugipedia_card_number;name;rarities` (múltiplas raridades separadas por `|`).
- **Regra:** gera `YUGIPEDIA_PREVIEW`, separando sufixos MYP (`P1`, `P2`, `A`) via tags de nome (`Extended Art`, `Alt Art`, `Overframe`).

## 5. Upload em Lote (App -> MYP v1.9.1)
- **Arquivo:** `upload_myp_<colecao>_<modo>_<YYYY-MM-DD>.csv`
- **Colunas:** `item_id_local;idestoque;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade;preco;acao`
- **`acao`:** `ATUALIZAR` (qtd > 0 e preço > 0), `CRIAR` (nova linha sem `idestoque` de carta que já possui outra linha no MYP ou na exportação — obriga criação via `<a class="add-estoque">` sem sobrescrever linha ocupada) ou `ZERAR` (qtd = 0 para itens com `ja_no_myp = 1`).
- **Trava anti-colisão (v1.9.1):** a exportação bloqueia com HTTP 400 se houver linhas irmãs ativas com mesma variante e mesmo preço; use `Desempatar +R$ 0,01` ou mescle duplicadas antes de exportar.

## 6. Log de Confirmação (MYP v1.9.1 -> App)
- **Arquivo:** `log_sync_myp_<colecao>_<YYYY-MM-DD>_<HHMMSS>.csv`
- **Detecção:** contém `sync_resultado`.
- **Colunas:** `item_id_local;idestoque_final;idproduto;codigo;nome;idioma;qualidade;raridade;status;quantidade;preco;acao;sync_resultado;detalhe`
- **Valores de `sync_resultado`:**
  - Sucesso (`sincronizado_myp = 1`): `OK`, `IGNORADA_JA_ZERADA`
  - Pendente/Falha (`sincronizado_myp = 0`): `CONFLITO_ID_ESTOQUE`, `ERRO_DUPLICADA_MYP`, `ERRO_VALIDACAO_MYP`, `ERRO_CRIAR_LINHA_MYP`, `ERRO_SELECT_NAO_ENCONTRADO`, `BLOQUEADO_OUTRA_VARIANTE_NA_TELA`, `NAO_ENCONTRADA_VARIANTE_EXTRA`, `NAO_ENCONTRADA`, `ID_ESTOQUE_NAO_ENCONTRADO`, `FALHA_SALVAMENTO`, `IGNORADA_SEM_QTD`, `IGNORADA_QTD_INVALIDA`, `IGNORADA_SEM_PRECO`
- **Cadastro em 1 passada (v1.9.1):** quando há 2ª variante ou preço diferente sem linha livre na tela (ou `acao=CRIAR`), o userscript clica automaticamente em `<a class="add-estoque">` e valida `.help-block`/`.has-error` após salvar; o backend impede atribuição duplicada de `idestoque_myp` via `CONFLITO_ID_ESTOQUE`.

## 7. Pedido MYP via Clipboard (`controle_ygo_pedido_myp_v1`) (MYP v1.9 -> App)
- **Origem:** página de detalhe de pedido de venda (`/pedido/<id>` com `article#pedido-view`) via botão **Copiar Pedido p/ Controle YGO**.
- **Endpoint de resolução:** `POST /api/vendas/importar-pedido-myp`
- **Campos do payload JSON:**
  - `schema`: `"controle_ygo_pedido_myp_v1"`
  - `pedido_id`, `data` (`YYYY-MM-DD`), `status_pagamento` (`PAGO` ou `PENDENTE`)
  - `comprador`: `{ nome, apelido_myp, cidade, cpf, email, cep, logradouro, numero, complemento, bairro, uf }` (capturado de `#comprador-box` apenas no clipboard local para importação no app offline)
  - `rastreio`: `{ codigo_rastreio, transportadora }` (capturado de `#status-box` / `.icone-copiar-rastreio`)
  - `valores`: `{ subtotal_centavos, frete_recebido_centavos, frete_modalidade, taxa_myp_centavos, taxa_pct, liquido_myp_centavos }` (todos os valores monetários em centavos inteiros)
  - `itens`: lista de `{ idestoque_myp, idproduto, codigo, nome, idioma, raridade, qualidade, quantidade, preco_unitario_centavos, total_centavos }`
- **Resolução no backend:** proteção contra duplicidade (`observacao LIKE '%Pedido MYP #<id>%'`), match de cliente por `apelido_myp`/`nome` (com preenchimento automático de endereço/CPF na criação/atualização) e cruzamento de estoque em 3 níveis (`idestoque_myp` -> `idproduto` + variante -> `codigo` + variante, com desempate por `preco_unitario_centavos` e fallback `PARCIAL`).

## 8. Suporte Multi-Jogo (`YGO` + `PKM`) (MYP v1.8 <-> App)
- **Detecção automática de jogo:** `POST /api/importar/csv` e `POST /api/importar/lote` aceitam `jogo_manual` (`""` auto, `"YGO"` ou `"PKM"`). Sem seleção manual, códigos `pokemon_*` (ex.: `pokemon_pbl_001/084`) ou nome de arquivo com `pokemon`/`pkm` classificam a coleção como `PKM`; demais casos usam `YGO`.
- **Campos MYP Pokémon:** o userscript `v1.8` detecta `idmarca=2` / `/pokemon/produto/` / `pokemon_` e lê `select[name="Estoque[idraridade]"], select[name="Estoque[idfoil]"]` mantendo o mesmo formato de CSV (`raridade` no CSV corresponde à **Versão** no Pokémon).
