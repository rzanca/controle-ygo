import re
import sqlite3
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

DB_PATH = Path(__file__).parent / "estoque_ygo.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS colecoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome_slug TEXT UNIQUE NOT NULL,
                nome_exibicao TEXT NOT NULL,
                jogo TEXT NOT NULL DEFAULT 'YGO',
                opcoes_json TEXT DEFAULT '{}',
                ultima_cotacao_em TEXT,
                myp_idedicao TEXT DEFAULT '',
                myp_idmarca TEXT DEFAULT '',
                myp_url TEXT DEFAULT '',
                yugipedia_url TEXT DEFAULT ''
            );
            
            CREATE TABLE IF NOT EXISTS sync_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data_hora TEXT NOT NULL,
                colecao_id INTEGER REFERENCES colecoes(id) ON DELETE SET NULL,
                colecao_slug TEXT NOT NULL,
                total_ok INTEGER NOT NULL DEFAULT 0,
                total_falhas INTEGER NOT NULL DEFAULT 0,
                total_pendentes INTEGER NOT NULL DEFAULT 0,
                detalhes_json TEXT DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS catalogo_cartas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                colecao_id INTEGER NOT NULL REFERENCES colecoes(id) ON DELETE CASCADE,
                idproduto TEXT NOT NULL,
                codigo TEXT NOT NULL,
                nome TEXT NOT NULL,
                qtd_mercado INTEGER DEFAULT 0,
                min_preco_centavos INTEGER,
                med_preco_centavos INTEGER,
                raridades_possiveis_json TEXT DEFAULT '[]',
                atualizado_em TEXT,
                UNIQUE(colecao_id, idproduto)
            );

            CREATE TABLE IF NOT EXISTS estoque_itens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                catalogo_id INTEGER NOT NULL REFERENCES catalogo_cartas(id) ON DELETE CASCADE,
                idestoque_myp TEXT DEFAULT '',
                idioma TEXT DEFAULT '',
                qualidade TEXT DEFAULT '',
                raridade TEXT DEFAULT '',
                status TEXT DEFAULT '',
                quantidade INTEGER NOT NULL DEFAULT 0,
                preco_venda_centavos INTEGER,
                observacao TEXT DEFAULT '',
                precificado_auto INTEGER NOT NULL DEFAULT 0,
                ja_no_myp INTEGER NOT NULL DEFAULT 0,
                sincronizado_myp INTEGER NOT NULL DEFAULT 1,
                atualizado_em TEXT,
                entrada_estoque_em TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS compras_lotes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                tipo TEXT NOT NULL,
                descricao TEXT NOT NULL,
                colecao_id INTEGER REFERENCES colecoes(id) ON DELETE SET NULL,
                valor_total_centavos INTEGER NOT NULL,
                observacao TEXT DEFAULT '',
                fornecedor TEXT DEFAULT '',
                frete_centavos INTEGER NOT NULL DEFAULT 0,
                desconto_centavos INTEGER NOT NULL DEFAULT 0,
                jogo TEXT NOT NULL DEFAULT 'YGO'
            );

            CREATE TABLE IF NOT EXISTS compra_itens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                compra_id INTEGER NOT NULL REFERENCES compras_lotes(id) ON DELETE CASCADE,
                colecao_id INTEGER REFERENCES colecoes(id) ON DELETE SET NULL,
                descricao TEXT NOT NULL,
                quantidade INTEGER NOT NULL DEFAULT 1,
                valor_centavos INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS vendas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                canal TEXT NOT NULL,
                comprador TEXT DEFAULT '',
                subtotal_cartas_centavos INTEGER NOT NULL,
                taxa_myp_centavos INTEGER NOT NULL DEFAULT 0,
                frete_recebido_centavos INTEGER NOT NULL DEFAULT 0,
                frete_custo_real_centavos INTEGER NOT NULL DEFAULT 0,
                custo_embalagem_centavos INTEGER NOT NULL DEFAULT 0,
                liquido_centavos INTEGER NOT NULL,
                observacao TEXT DEFAULT '',
                codigo_rastreio TEXT DEFAULT '',
                transportadora TEXT DEFAULT '',
                melhor_envio_order_id TEXT DEFAULT '',
                melhor_envio_status TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS venda_itens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venda_id INTEGER NOT NULL REFERENCES vendas(id) ON DELETE CASCADE,
                estoque_item_id INTEGER REFERENCES estoque_itens(id) ON DELETE SET NULL,
                codigo_snapshot TEXT NOT NULL,
                nome_snapshot TEXT NOT NULL,
                variante_snapshot TEXT DEFAULT '',
                quantidade INTEGER NOT NULL,
                preco_unitario_centavos INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS despesas_operacionais (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                categoria TEXT NOT NULL,
                descricao TEXT NOT NULL,
                valor_centavos INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                apelido_myp TEXT DEFAULT '',
                whatsapp TEXT DEFAULT '',
                cidade TEXT DEFAULT '',
                observacao TEXT DEFAULT '',
                criado_em TEXT,
                cpf TEXT DEFAULT '',
                email TEXT DEFAULT '',
                cep TEXT DEFAULT '',
                logradouro TEXT DEFAULT '',
                numero TEXT DEFAULT '',
                complemento TEXT DEFAULT '',
                bairro TEXT DEFAULT '',
                uf TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS reservas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                criado_em TEXT NOT NULL,
                valido_ate TEXT NOT NULL,
                cliente_id INTEGER REFERENCES clientes(id) ON DELETE SET NULL,
                comprador TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'ATIVA',
                observacao TEXT DEFAULT '',
                venda_id INTEGER REFERENCES vendas(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS reserva_itens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reserva_id INTEGER NOT NULL REFERENCES reservas(id) ON DELETE CASCADE,
                estoque_item_id INTEGER REFERENCES estoque_itens(id) ON DELETE SET NULL,
                codigo_snapshot TEXT DEFAULT '',
                nome_snapshot TEXT DEFAULT '',
                variante_snapshot TEXT DEFAULT '',
                quantidade INTEGER NOT NULL,
                preco_unitario_centavos INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS lote_undo_snapshot (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                token TEXT NOT NULL,
                criado_em TEXT NOT NULL,
                descricao TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS app_config (
                chave TEXT PRIMARY KEY,
                valor_json TEXT NOT NULL,
                atualizado_em TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS catalogo_livro_ofertas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                catalogo_id INTEGER NOT NULL REFERENCES catalogo_cartas(id) ON DELETE CASCADE,
                raridade_norm TEXT NOT NULL DEFAULT '',
                raridade_exibicao TEXT NOT NULL DEFAULT '',
                qualidade_grupo TEXT NOT NULL DEFAULT 'NM',
                idioma_grupo TEXT NOT NULL DEFAULT 'TODOS',
                qtd_ofertas INTEGER NOT NULL DEFAULT 0,
                qtd_unidades INTEGER NOT NULL DEFAULT 0,
                p1_centavos INTEGER,
                p2_centavos INTEGER,
                p3_centavos INTEGER,
                mediana_top3_centavos INTEGER,
                mediana_top5_centavos INTEGER,
                ref_anterior_centavos INTEGER,
                atualizado_em TEXT NOT NULL,
                UNIQUE(catalogo_id, raridade_norm, qualidade_grupo, idioma_grupo)
            );

            CREATE TABLE IF NOT EXISTS bridge_inbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tipo TEXT NOT NULL,
                colecao_id INTEGER REFERENCES colecoes(id) ON DELETE SET NULL,
                referencia_externa TEXT DEFAULT '',
                titulo TEXT NOT NULL,
                resumo_json TEXT DEFAULT '{}',
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDENTE',
                criado_em TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS bridge_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tipo TEXT NOT NULL,
                modo TEXT NOT NULL DEFAULT 'FETCH_LEITURA',
                status TEXT NOT NULL DEFAULT 'ATIVO',
                itens_json TEXT NOT NULL DEFAULT '[]',
                indice_atual INTEGER NOT NULL DEFAULT 0,
                resultados_json TEXT NOT NULL DEFAULT '[]',
                criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_catalogo_colecao ON catalogo_cartas(colecao_id);
            CREATE INDEX IF NOT EXISTS idx_bridge_inbox_status ON bridge_inbox(status, id);
            CREATE INDEX IF NOT EXISTS idx_bridge_jobs_status ON bridge_jobs(status, id);
            CREATE INDEX IF NOT EXISTS idx_livro_catalogo ON catalogo_livro_ofertas(catalogo_id);
            CREATE INDEX IF NOT EXISTS idx_estoque_catalogo ON estoque_itens(catalogo_id);
            CREATE INDEX IF NOT EXISTS idx_vendas_data ON vendas(data);
            CREATE INDEX IF NOT EXISTS idx_compras_data ON compras_lotes(data);
            CREATE INDEX IF NOT EXISTS idx_compra_itens_compra ON compra_itens(compra_id);
            CREATE INDEX IF NOT EXISTS idx_compra_itens_colecao ON compra_itens(colecao_id);
            CREATE INDEX IF NOT EXISTS idx_despesas_data ON despesas_operacionais(data);
            CREATE INDEX IF NOT EXISTS idx_reservas_status ON reservas(status);
            CREATE INDEX IF NOT EXISTS idx_reserva_itens_reserva ON reserva_itens(reserva_id);
            CREATE INDEX IF NOT EXISTS idx_reserva_itens_estoque ON reserva_itens(estoque_item_id);
            """
        )

        cols_col = {r["name"] for r in conn.execute("PRAGMA table_info(colecoes)").fetchall()}
        if "jogo" not in cols_col:
            conn.execute("ALTER TABLE colecoes ADD COLUMN jogo TEXT NOT NULL DEFAULT 'YGO'")
        for col_bridge in ("myp_idedicao", "myp_idmarca", "myp_url", "yugipedia_url"):
            if col_bridge not in cols_col:
                conn.execute(f"ALTER TABLE colecoes ADD COLUMN {col_bridge} TEXT DEFAULT ''")
        conn.execute("UPDATE colecoes SET jogo = 'YGO' WHERE jogo IS NULL OR TRIM(jogo) = ''")

        cols_compras = {r["name"] for r in conn.execute("PRAGMA table_info(compras_lotes)").fetchall()}
        if "fornecedor" not in cols_compras:
            conn.execute("ALTER TABLE compras_lotes ADD COLUMN fornecedor TEXT DEFAULT ''")
        if "frete_centavos" not in cols_compras:
            conn.execute("ALTER TABLE compras_lotes ADD COLUMN frete_centavos INTEGER NOT NULL DEFAULT 0")
        if "desconto_centavos" not in cols_compras:
            conn.execute("ALTER TABLE compras_lotes ADD COLUMN desconto_centavos INTEGER NOT NULL DEFAULT 0")
        if "jogo" not in cols_compras:
            conn.execute("ALTER TABLE compras_lotes ADD COLUMN jogo TEXT NOT NULL DEFAULT 'YGO'")

        cols_cat = {r["name"] for r in conn.execute("PRAGMA table_info(catalogo_cartas)").fetchall()}
        if "raridades_possiveis_json" not in cols_cat:
            conn.execute("ALTER TABLE catalogo_cartas ADD COLUMN raridades_possiveis_json TEXT DEFAULT '[]'")

        cols_estoque = {r["name"] for r in conn.execute("PRAGMA table_info(estoque_itens)").fetchall()}
        if "entrada_estoque_em" not in cols_estoque:
            conn.execute("ALTER TABLE estoque_itens ADD COLUMN entrada_estoque_em TEXT DEFAULT ''")
        conn.execute(
            """
            UPDATE estoque_itens
            SET entrada_estoque_em = COALESCE(atualizado_em, '')
            WHERE quantidade > 0
              AND (entrada_estoque_em IS NULL OR TRIM(entrada_estoque_em) = '')
            """
        )

        # Migração segura de Vendas (clientes, desconto e controle de pagamento)
        cols_vendas = {r["name"] for r in conn.execute("PRAGMA table_info(vendas)").fetchall()}
        if "cliente_id" not in cols_vendas:
            conn.execute("ALTER TABLE vendas ADD COLUMN cliente_id INTEGER REFERENCES clientes(id) ON DELETE SET NULL")
        if "desconto_centavos" not in cols_vendas:
            conn.execute("ALTER TABLE vendas ADD COLUMN desconto_centavos INTEGER NOT NULL DEFAULT 0")
        if "forma_pagamento" not in cols_vendas:
            conn.execute("ALTER TABLE vendas ADD COLUMN forma_pagamento TEXT NOT NULL DEFAULT 'PIX'")
        if "status_pagamento" not in cols_vendas:
            conn.execute("ALTER TABLE vendas ADD COLUMN status_pagamento TEXT NOT NULL DEFAULT 'PAGO'")
        for col_v in ("codigo_rastreio", "transportadora", "melhor_envio_order_id", "melhor_envio_status"):
            if col_v not in cols_vendas:
                conn.execute(f"ALTER TABLE vendas ADD COLUMN {col_v} TEXT DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_vendas_cliente ON vendas(cliente_id)")

        cols_clientes = {r["name"] for r in conn.execute("PRAGMA table_info(clientes)").fetchall()}
        for col_c in ("cpf", "email", "cep", "logradouro", "numero", "complemento", "bairro", "uf"):
            if col_c not in cols_clientes:
                conn.execute(f"ALTER TABLE clientes ADD COLUMN {col_c} TEXT DEFAULT ''")

        # Migra compradores já registrados em vendas antigas para a tabela clientes
        antigos = conn.execute(
            "SELECT DISTINCT TRIM(comprador) AS nome FROM vendas WHERE TRIM(COALESCE(comprador, '')) != '' AND cliente_id IS NULL"
        ).fetchall()
        for row in antigos:
            nome_ant = row["nome"]
            cli = conn.execute("SELECT id FROM clientes WHERE LOWER(nome) = LOWER(?)", (nome_ant,)).fetchone()
            if cli:
                cli_id = cli["id"]
            else:
                cur = conn.execute(
                    "INSERT INTO clientes (nome, criado_em) VALUES (?, datetime('now', 'localtime'))",
                    (nome_ant,),
                )
                cli_id = cur.lastrowid
            conn.execute(
                "UPDATE vendas SET cliente_id = ? WHERE cliente_id IS NULL AND LOWER(TRIM(comprador)) = LOWER(?)",
                (cli_id, nome_ant),
            )

def parse_centavos(valor) -> int | None:
    if valor is None:
        return None
    s = str(valor).strip()
    if not s:
        return None
    s = re.sub(r"[R$\s]", "", s, flags=re.IGNORECASE)
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        dec = Decimal(s)
        if dec < 0:
            return None
        return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except InvalidOperation:
        return None


def parse_int(valor, default: int = 0) -> int:
    if valor is None:
        return default
    digitos = re.sub(r"[^\d-]", "", str(valor))
    if not digitos or digitos == "-":
        return default
    try:
        return int(digitos)
    except ValueError:
        return default


def format_csv_preco(centavos: int | None) -> str:
    if centavos is None or centavos <= 0:
        return ""
    return f"{centavos / 100:.2f}".replace(".", ",")


def extrair_slug_colecao(filename: str) -> str:
    nome = Path(filename).stem
    nome = re.sub(r"^(log_sync_myp_|upload_myp_|mypcards_|yugipedia_)", "", nome, flags=re.IGNORECASE)
    nome = re.sub(r"_\d{4}-\d{2}-\d{2}$", "", nome)
    nome = re.sub(r"_(opcoes|estoque)$", "", nome, flags=re.IGNORECASE)
    return nome.strip("_") or "colecao_sem_nome"


def normalizar_texto(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip()


def normalizar_jogo(jogo: str | None) -> str:
    j = str(jogo or "").strip().upper()
    return j if j in ("YGO", "PKM") else ""


def detectar_jogo_por_registros(registros: list[dict], filename: str = "", jogo_manual: str = "") -> str:
    manual = normalizar_jogo(jogo_manual)
    if manual:
        return manual
    for reg in registros or []:
        cod = str(reg.get("codigo") or reg.get("yugipedia_card_number") or "").strip().lower()
        if cod.startswith("pokemon_"):
            return "PKM"
        if cod.startswith("yugioh_"):
            return "YGO"
    fname = str(filename or "").lower()
    if "pokemon" in fname or "pkm" in fname:
        return "PKM"
    return "YGO"


def normalizar_codigo_carta(codigo: str) -> dict:
    """
    Decompõe 'yugioh_mams-en001p1', 'MAMS-EN001' ou 'pokemon_pbl_001/084' em:
    - exato: 'MAMS-EN001P1' ou 'PBL-001/084'
    - base: 'MAMS-EN001' (sem sufixo de variante P1, P2, A, B...)
    - base_sem_regiao: 'MAMS-001' (casa EN com PT)
    - sufixo: 'P1' (ou '' se versão principal)
    """
    c = str(codigo or "").strip()
    eh_pokemon = bool(re.match(r"^pokemon[_\-\s]+", c, flags=re.IGNORECASE))
    if eh_pokemon:
        c = re.sub(r"^pokemon[_\-\s]+", "", c, flags=re.IGNORECASE)
        exato = c.upper()
        m_pkm = re.match(r"^([A-Z0-9]+)[_\-\s]+(\d+(?:/\d+)?[A-Z]*)$", exato)
        if m_pkm:
            cod_pkm = f"{m_pkm.group(1)}-{m_pkm.group(2)}"
            return {"exato": cod_pkm, "base": cod_pkm, "base_sem_regiao": cod_pkm, "sufixo": ""}
        return {"exato": exato, "base": exato, "base_sem_regiao": exato, "sufixo": ""}

    c = re.sub(r"^yugioh[_\-\s]*", "", c, flags=re.IGNORECASE)
    exato = c.upper()

    m_pkm_sem_pref = re.match(r"^([A-Z0-9]{2,6})-(\d+/\d+[A-Z]*)$", exato)
    if m_pkm_sem_pref:
        return {"exato": exato, "base": exato, "base_sem_regiao": exato, "sufixo": ""}

    m = re.match(r"^([A-Z0-9]+)-(?:(EN|PT|DE|FR|IT|ES|JP|KR|AE|SP))?([A-Z]*\d+)(?:-?([A-Z]\d*|[A-Z]+))?$", exato)
    if m:
        set_code, reg, num, suf = m.group(1), (m.group(2) or ""), m.group(3), (m.group(4) or "")
        base = f"{set_code}-{reg}{num}"
        base_sem_regiao = f"{set_code}-{num}"
        return {"exato": exato, "base": base, "base_sem_regiao": base_sem_regiao, "sufixo": suf}

    return {"exato": exato, "base": exato, "base_sem_regiao": exato, "sufixo": ""}


def extrair_tags_variante(nome: str) -> set[str]:
    n = normalizar_texto(nome)
    tags = set()
    if any(k in n for k in ("extended art", "arte estendida", "full art", "arte completa")):
        tags.add("extended_art")
    if "overframe" in n:
        tags.add("overframe")
    if any(k in n for k in ("alternate art", "alt art", "arte alternativa", "art alternativa", "nova arte", "new artwork", "2nd artwork")):
        tags.add("alt_art")
    if any(k in n for k in ("3rd artwork", "terceira arte")):
        tags.add("art_3")
    if any(k in n for k in ("4th artwork", "quarta arte")):
        tags.add("art_4")
    return tags


RARIDADE_ALIASES = {
    "common": ["comum", "common"],
    "short print": ["short print", "comum", "common"],
    "super short print": ["super short print", "comum", "common"],
    "rare": ["rara", "rare"],
    "super rare": ["super rara", "super rare"],
    "ultra rare": ["ultra rara", "ultra rare"],
    "secret rare": ["secreta rara", "rara secreta", "secret rare"],
    "prismatic secret rare": ["prismatic secret rare", "secreta prismatica", "rara secreta prismatica"],
    "quarter century secret rare": ["quarter century secret rare", "quarter century", "qcsr"],
    "platinum secret rare": ["platinum secret rare", "secreta platina"],
    "ultimate rare": ["ultimate rare", "ultimate rara"],
    "prismatic ultimate rare": ["prismatic ultimate rare"],
    "collector s rare": ["collector s rare", "collectors rare", "rara de colecionador"],
    "prismatic collector s rare": ["prismatic collector s rare", "prismatic collectors rare"],
    "starlight rare": ["starlight rare"],
    "grand master rare": ["grand master rare", "grao mestre", "rara grao mestre"],
    "ghost rare": ["ghost rare", "rara fantasma"],
    "gold rare": ["gold rare", "rara dourada"],
    "premium gold rare": ["premium gold rare"],
    "gold secret rare": ["gold secret rare"],
    "mosaic rare": ["mosaic rare"],
    "shatterfoil rare": ["shatterfoil rare"],
    "starfoil rare": ["starfoil rare"],
    "parallel rare": ["parallel rare", "paralela"],
    "ultra parallel rare": ["ultra parallel rare"],
    "super parallel rare": ["super parallel rare"],
    "normal parallel rare": ["normal parallel rare", "parallel rare", "comum"],
}


def mapear_raridade_myp_detalhado(raridade_yugipedia: str, opcoes_myp: list[str]) -> tuple[str, bool]:
    bruto = str(raridade_yugipedia or "").strip()
    if not bruto:
        return "", False
    if not opcoes_myp:
        return bruto, False

    mapa_opcoes = {normalizar_texto(op): op for op in opcoes_myp if op}
    alvo_norm = normalizar_texto(bruto)

    if alvo_norm in mapa_opcoes:
        return mapa_opcoes[alvo_norm], True

    for alias in RARIDADE_ALIASES.get(alvo_norm, []):
        alias_norm = normalizar_texto(alias)
        if alias_norm in mapa_opcoes:
            return mapa_opcoes[alias_norm], True

    return bruto, False