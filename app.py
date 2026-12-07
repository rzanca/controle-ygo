import csv
import io
import json
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from database import (
    DB_PATH,
    extrair_slug_colecao,
    extrair_tags_variante,
    format_csv_preco,
    get_conn,
    init_db,
    mapear_raridade_myp_detalhado,
    normalizar_codigo_carta,
    parse_centavos,
    parse_int,
)

app = FastAPI(title="Controle YGO + MYP")
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

init_db()


@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


def agora_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ler_csv_upload(raw_bytes: bytes) -> tuple[list[str], list[dict]]:
    texto = raw_bytes.decode("utf-8-sig", errors="replace")
    linhas = [l for l in texto.splitlines() if l.strip()]
    if not linhas:
        return [], []
    sep = ";" if ";" in linhas[0] else ","
    reader = csv.DictReader(io.StringIO("\n".join(linhas)), delimiter=sep)
    headers = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
    registros = []
    for row in reader:
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        registros.append(norm)
    return headers, registros


def garantir_colecao(conn, slug: str, nome_exibicao: str | None = None) -> int:
    row = conn.execute("SELECT id FROM colecoes WHERE nome_slug = ?", (slug,)).fetchone()
    if row:
        return row["id"]
    exib = (nome_exibicao or slug.replace("_", " ")).strip()
    cur = conn.execute(
        "INSERT INTO colecoes (nome_slug, nome_exibicao, ultima_cotacao_em) VALUES (?, ?, ?)",
        (slug, exib, agora_iso()),
    )
    return cur.lastrowid


# ---------------- Modelos Pydantic ----------------


class EstoqueUpdate(BaseModel):
    idioma: Optional[str] = None
    qualidade: Optional[str] = None
    raridade: Optional[str] = None
    status: Optional[str] = None
    quantidade: Optional[int] = None
    preco_venda_centavos: Optional[int] = None
    limpar_preco: bool = False
    observacao: Optional[str] = None


class NovaVariante(BaseModel):
    catalogo_id: int
    idioma: str = ""
    qualidade: str = ""
    raridade: str = ""
    status: str = ""
    quantidade: int = 0
    preco_venda_centavos: Optional[int] = None
    observacao: str = ""


class PrecificacaoLote(BaseModel):
    base: str = "min"
    percentual: float = 0.0
    piso_centavos: int = 50
    arredondamento_centavos: int = 10
    escopo: str = "sem_preco"


class AplicarConciliacaoItem(BaseModel):
    acao: str
    estoque_item_id: Optional[int] = None
    idestoque_myp: str = ""
    idproduto: str = ""
    codigo: str = ""
    nome: str = ""
    idioma: str = ""
    qualidade: str = ""
    raridade: str = ""
    status: str = ""
    quantidade: int = 0
    preco_centavos: Optional[int] = None
    min_preco_centavos: Optional[int] = None
    med_preco_centavos: Optional[int] = None


class AplicarConciliacaoPayload(BaseModel):
    colecao_id: int
    itens: list[AplicarConciliacaoItem]


class AplicarYugipediaItem(BaseModel):
    catalogo_id: int
    raridade_padrao: str
    raridades_possiveis: list[str]
    atualizar_linhas_estoque: bool = True


class AplicarYugipediaPayload(BaseModel):
    colecao_id: int
    itens: list[AplicarYugipediaItem]


class CompraCreate(BaseModel):
    data: str
    tipo: str
    descricao: str
    colecao_id: Optional[int] = None
    valor_total_centavos: int
    observacao: str = ""


class DespesaCreate(BaseModel):
    data: str
    categoria: str
    descricao: str
    valor_centavos: int

class ClienteIn(BaseModel):
    nome: str
    apelido_myp: str = ""
    whatsapp: str = ""
    cidade: str = ""
    observacao: str = ""


class VendaItemIn(BaseModel):
    estoque_item_id: int
    quantidade: int
    preco_unitario_centavos: int


class VendaCreate(BaseModel):
    data: str
    canal: str
    cliente_id: Optional[int] = None
    comprador: str = ""
    salvar_cliente_novo: bool = False
    desconto_centavos: int = 0
    forma_pagamento: str = "PIX"
    status_pagamento: str = "PAGO"
    taxa_myp_centavos: int = 0
    frete_recebido_centavos: int = 0
    frete_custo_real_centavos: int = 0
    custo_embalagem_centavos: int = 0
    observacao: str = ""
    marcar_pendente_myp: bool = True
    itens: list[VendaItemIn]


class VendaUpdate(BaseModel):
    status_pagamento: Optional[str] = None
    forma_pagamento: Optional[str] = None
    observacao: Optional[str] = None
    cliente_id: Optional[int] = None
    comprador: Optional[str] = None


# ---------------- Rotas Principais ----------------

@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/backup")
def baixar_backup():
    if not DB_PATH.exists():
        raise HTTPException(404, "Banco de dados ainda não existe.")
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    return FileResponse(
        DB_PATH,
        filename=f"backup_estoque_ygo_{stamp}.db",
        media_type="application/octet-stream",
    )


# ---------------- Coleções & Importação MYP / Yugipedia ----------------

@app.get("/api/colecoes")
def listar_colecoes():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                c.id,
                c.nome_slug,
                c.nome_exibicao,
                c.ultima_cotacao_em,
                COUNT(DISTINCT cat.id) AS total_catalogo,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 THEN e.quantidade ELSE 0 END), 0) AS total_unidades,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND (e.preco_venda_centavos IS NULL OR e.preco_venda_centavos <= 0) THEN 1 ELSE 0 END), 0) AS sem_preco,
                COALESCE(SUM(CASE WHEN e.sincronizado_myp = 0 AND (e.quantidade > 0 OR e.ja_no_myp = 1) THEN 1 ELSE 0 END), 0) AS pendentes_sync,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND e.preco_venda_centavos > 0 THEN e.quantidade * e.preco_venda_centavos ELSE 0 END), 0) AS valor_estoque_centavos
            FROM colecoes c
            LEFT JOIN catalogo_cartas cat ON cat.colecao_id = c.id
            LEFT JOIN estoque_itens e ON e.catalogo_id = cat.id
            GROUP BY c.id
            ORDER BY c.nome_exibicao ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def analisar_yugipedia_preview(conn, col_id: int, col_slug: str, opcoes_json: str, registros: list[dict]) -> dict:
    opcoes_dict = json.loads(opcoes_json or "{}")
    opcoes_raridades = opcoes_dict.get("raridades") or []

    yugi_entradas = []
    raridades_nao_mapeadas = []

    for idx, reg in enumerate(registros):
        cod_y = reg.get("yugipedia_card_number") or reg.get("card number") or ""
        nome_y = reg.get("name") or ""
        rars_raw = reg.get("rarities") or reg.get("rarity") or ""
        if not cod_y or not rars_raw:
            continue

        info_cod = normalizar_codigo_carta(cod_y)
        tags = extrair_tags_variante(nome_y)
        rars_orig = [p.strip() for p in re.split(r"[|\n]+", rars_raw) if p.strip()]
        rars_map = []
        tem_nao_mapeada = False
        for r_orig in rars_orig:
            r_m, ok = mapear_raridade_myp_detalhado(r_orig, opcoes_raridades)
            if not ok and r_orig not in raridades_nao_mapeadas:
                raridades_nao_mapeadas.append(r_orig)
            if not ok:
                tem_nao_mapeada = True
            if r_m and r_m not in rars_map:
                rars_map.append(r_m)

        yugi_entradas.append(
            {
                "idx": idx,
                "codigo": cod_y,
                "nome": nome_y,
                "base_sem_regiao": info_cod["base_sem_regiao"],
                "sufixo": info_cod["sufixo"],
                "tags": sorted(tags),
                "raridades_originais": rars_orig,
                "raridades_mapeadas": rars_map,
                "tem_nao_mapeada": tem_nao_mapeada,
            }
        )

    yugi_por_base: dict[str, list[dict]] = {}
    for ye in yugi_entradas:
        yugi_por_base.setdefault(ye["base_sem_regiao"], []).append(ye)

    cartas = conn.execute(
        """
        SELECT
            cat.id AS catalogo_id,
            cat.codigo,
            cat.nome,
            (SELECT e.raridade FROM estoque_itens e WHERE e.catalogo_id = cat.id ORDER BY e.id ASC LIMIT 1) AS raridade_atual,
            (SELECT MAX(e.ja_no_myp) FROM estoque_itens e WHERE e.catalogo_id = cat.id) AS ja_no_myp,
            (SELECT COALESCE(SUM(e.quantidade), 0) FROM estoque_itens e WHERE e.catalogo_id = cat.id) AS qtd_estoque
        FROM catalogo_cartas cat
        WHERE cat.colecao_id = ?
        ORDER BY cat.codigo ASC
        """,
        (col_id,),
    ).fetchall()

    myp_por_base: dict[str, list[dict]] = {}
    for c in cartas:
        cd = dict(c)
        info_c = normalizar_codigo_carta(cd["codigo"])
        cd["_cod"] = info_c
        cd["_tags"] = extrair_tags_variante(cd["nome"])
        myp_por_base.setdefault(info_c["base_sem_regiao"], []).append(cd)

    itens_preview = []
    usados_yugi = set()
    resumo = {"ok": 0, "atencao": 0, "sem_match": 0, "ja_no_myp": 0}

    for base, grupo_myp in myp_por_base.items():
        candidatos = yugi_por_base.get(base, [])
        usados_no_grupo = set()

        for cm in grupo_myp:
            melhor = None
            confianca = "SEM_MATCH"
            motivo = "Código não encontrado no CSV do Yugipedia"

            if candidatos:
                mesma_tag = [
                    y for y in candidatos
                    if y["idx"] not in usados_no_grupo and set(y["tags"]) == cm["_tags"]
                ]
                if mesma_tag:
                    melhor = mesma_tag[0]
                    confianca = "OK"
                    motivo = "Código + variante confirmados" if cm["_tags"] else "Código confirmado"
                else:
                    if cm["_cod"]["sufixo"]:
                        com_tag = [y for y in candidatos if y["idx"] not in usados_no_grupo and len(y["tags"]) > 0]
                        if com_tag:
                            melhor = com_tag[0]
                            confianca = "ATENCAO"
                            motivo = f"Casado por sufixo {cm['_cod']['sufixo']} com variante do Yugipedia — conferir"
                    if not melhor:
                        restantes = [y for y in candidatos if y["idx"] not in usados_no_grupo]
                        if len(restantes) == 1 and len(grupo_myp) == 1:
                            melhor = restantes[0]
                            confianca = "ATENCAO"
                            motivo = "Casado pelo código base (variante diferente) — conferir"
                        elif len(candidatos) == 1 and not cm["_cod"]["sufixo"]:
                            melhor = candidatos[0]
                            confianca = "ATENCAO"
                            motivo = "Mesmo código base com nome/tag diferente — conferir"

            if melhor:
                usados_no_grupo.add(melhor["idx"])
                usados_yugi.add(melhor["idx"])
                if melhor["tem_nao_mapeada"] and confianca == "OK":
                    confianca = "ATENCAO"
                    motivo = "Contém raridade não encontrada nas opções do MYP"

            ja_myp = bool(cm["ja_no_myp"])
            if ja_myp:
                resumo["ja_no_myp"] += 1

            if confianca == "OK":
                resumo["ok"] += 1
            elif confianca == "ATENCAO":
                resumo["atencao"] += 1
            else:
                resumo["sem_match"] += 1

            rars_orig = melhor["raridades_originais"] if melhor else []
            rars_map = melhor["raridades_mapeadas"] if melhor else []
            rar_padrao = rars_map[0] if rars_map else (cm["raridade_atual"] or "")

            itens_preview.append(
                {
                    "catalogo_id": cm["catalogo_id"],
                    "codigo_myp": cm["codigo"],
                    "nome_myp": cm["nome"],
                    "raridade_atual": cm["raridade_atual"] or "",
                    "ja_no_myp": ja_myp,
                    "qtd_estoque": cm["qtd_estoque"] or 0,
                    "status": confianca,
                    "motivo": motivo,
                    "yugipedia_idx": melhor["idx"] if melhor else None,
                    "yugipedia_codigo": melhor["codigo"] if melhor else "",
                    "yugipedia_nome": melhor["nome"] if melhor else "",
                    "raridades_originais": rars_orig,
                    "raridades_mapeadas": rars_map,
                    "raridade_padrao": rar_padrao,
                    "tem_nao_mapeada": melhor["tem_nao_mapeada"] if melhor else False,
                    "aplicar_sugerido": bool(melhor),
                    "atualizar_estoque_sugerido": bool(melhor) and (not ja_myp),
                }
            )

    yugi_sobrando = [y for y in yugi_entradas if y["idx"] not in usados_yugi]
    resumo["yugipedia_sobrando"] = len(yugi_sobrando)

    return {
        "tipo": "YUGIPEDIA_PREVIEW",
        "colecao_id": col_id,
        "colecao_slug": col_slug,
        "opcoes_raridades_myp": opcoes_raridades,
        "raridades_nao_mapeadas": raridades_nao_mapeadas,
        "resumo": resumo,
        "itens": itens_preview,
        "yugipedia_entradas": yugi_entradas,
    }


@app.post("/api/importar/csv")
async def importar_csv(
    file: UploadFile = File(...),
    colecao_slug_manual: str = Form(""),
    colecao_id_manual: str = Form(""),
):
    raw = await file.read()
    headers, registros = ler_csv_upload(raw)
    if not headers or not registros:
        raise HTTPException(400, "CSV vazio ou formato inválido.")

    col_id_forcado = int(colecao_id_manual) if colecao_id_manual.strip().isdigit() else None
    slug = (colecao_slug_manual or "").strip() or extrair_slug_colecao(file.filename or "colecao")
    hset = set(headers)

    def resolver_colecao(conn) -> tuple[int, str]:
        if col_id_forcado:
            row = conn.execute("SELECT id, nome_slug FROM colecoes WHERE id = ?", (col_id_forcado,)).fetchone()
            if not row:
                raise HTTPException(404, "Coleção destino selecionada não encontrada.")
            return row["id"], row["nome_slug"]
        cid = garantir_colecao(conn, slug)
        return cid, slug

# -1) Arquivo de LOG DE CONFIRMAÇÃO DO MYP (sincronização exata linha a linha)
    if "sync_resultado" in hset:
        agora = agora_iso()
        total_ok = 0
        total_falhas = 0
        total_pendentes = 0
        detalhes = []
        col_id_detectada = col_id_forcado
        col_slug_detectada = slug

        with get_conn() as conn:
            if col_id_detectada:
                rc = conn.execute("SELECT id, nome_slug FROM colecoes WHERE id = ?", (col_id_detectada,)).fetchone()
                if rc:
                    col_slug_detectada = rc["nome_slug"]

            for reg in registros:
                resultado = (reg.get("sync_resultado") or "").strip().upper()
                item_id_str = (reg.get("item_id_local") or "").strip()
                id_est_final = (reg.get("idestoque_final") or reg.get("idestoque") or "").strip()
                id_prod = (reg.get("idproduto") or "").strip()
                acao = (reg.get("acao") or "").strip().upper()
                qtd = parse_int(reg.get("quantidade"), 0)

                item_row = None
                if item_id_str.isdigit():
                    item_row = conn.execute(
                        """
                        SELECT e.*, cat.colecao_id, c.nome_slug
                        FROM estoque_itens e
                        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
                        JOIN colecoes c ON c.id = cat.colecao_id
                        WHERE e.id = ?
                        """,
                        (int(item_id_str),),
                    ).fetchone()

                if not item_row and col_id_detectada and id_prod:
                    item_row = conn.execute(
                        """
                        SELECT e.*, cat.colecao_id, c.nome_slug
                        FROM estoque_itens e
                        JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
                        JOIN colecoes c ON c.id = cat.colecao_id
                        WHERE cat.colecao_id = ? AND cat.idproduto = ?
                          AND LOWER(e.idioma) = LOWER(?) AND LOWER(e.qualidade) = LOWER(?) AND LOWER(e.raridade) = LOWER(?)
                        LIMIT 1
                        """,
                        (col_id_detectada, id_prod, reg.get("idioma", ""), reg.get("qualidade", ""), reg.get("raridade", "")),
                    ).fetchone()

                if item_row and not col_id_detectada:
                    col_id_detectada = item_row["colecao_id"]
                    col_slug_detectada = item_row["nome_slug"]

                eh_sucesso = resultado in ("OK", "IGNORADA_JA_ZERADA")

                if eh_sucesso:
                    total_ok += 1
                    if item_row:
                        eh_zero = (acao == "ZERAR") or (qtd == 0)
                        novo_id_est = "" if eh_zero else (id_est_final or item_row["idestoque_myp"] or "")
                        conn.execute(
                            """
                            UPDATE estoque_itens
                            SET sincronizado_myp = 1,
                                ja_no_myp = ?,
                                idestoque_myp = ?,
                                atualizado_em = ?
                            WHERE id = ?
                            """,
                            (0 if eh_zero else 1, novo_id_est, agora, item_row["id"]),
                        )
                else:
                    if resultado == "FALHA_SALVAMENTO":
                        total_falhas += 1
                    else:
                        total_pendentes += 1
                    if item_row:
                        conn.execute(
                            "UPDATE estoque_itens SET sincronizado_myp = 0, atualizado_em = ? WHERE id = ?",
                            (agora, item_row["id"]),
                        )

                detalhes.append(
                    {
                        "item_id_local": item_row["id"] if item_row else item_id_str,
                        "codigo": reg.get("codigo", ""),
                        "nome": reg.get("nome", ""),
                        "variante": " / ".join(filter(None, [reg.get("idioma", ""), reg.get("qualidade", ""), reg.get("raridade", "")])),
                        "quantidade": qtd,
                        "preco": reg.get("preco", ""),
                        "resultado": resultado,
                        "detalhe": reg.get("detalhe", ""),
                    }
                )

            conn.execute(
                """
                INSERT INTO sync_logs (data_hora, colecao_id, colecao_slug, total_ok, total_falhas, total_pendentes, detalhes_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (agora, col_id_detectada, col_slug_detectada, total_ok, total_falhas, total_pendentes, json.dumps(detalhes, ensure_ascii=False)),
            )

        return {
            "tipo": "SYNC_LOG",
            "colecao_id": col_id_detectada,
            "colecao_slug": col_slug_detectada,
            "total_ok": total_ok,
            "total_falhas": total_falhas,
            "total_pendentes": total_pendentes,
            "detalhes": detalhes,
            "mensagem": f"Log processado ({col_slug_detectada}): {total_ok} sincronizada(s) como OK, {total_pendentes} mantida(s) pendente(s), {total_falhas} falha(s).",
        }

    # 0) Arquivo do YUGIPEDIA -> abre reconciliação antes de gravar
    if "yugipedia_card_number" in hset or {"card number", "rarity"}.issubset(hset):
        with get_conn() as conn:
            if col_id_forcado:
                row_col = conn.execute("SELECT id, nome_slug, opcoes_json FROM colecoes WHERE id = ?", (col_id_forcado,)).fetchone()
            else:
                row_col = conn.execute("SELECT id, nome_slug, opcoes_json FROM colecoes WHERE nome_slug = ?", (slug,)).fetchone()

            if not row_col:
                raise HTTPException(
                    400,
                    "Selecione no dropdown 'Coleção destino' a coleção já importada do MYP antes de analisar o CSV do Yugipedia.",
                )

            return analisar_yugipedia_preview(
                conn, row_col["id"], row_col["nome_slug"], row_col["opcoes_json"] or "{}", registros
            )

    # 1) Arquivo de OPÇÕES
    if {"idiomas", "qualidades", "raridades"}.issubset(hset):
        opcoes = {
            "idiomas": sorted({r.get("idiomas", "") for r in registros if r.get("idiomas")}),
            "qualidades": sorted({r.get("qualidades", "") for r in registros if r.get("qualidades")}),
            "raridades": sorted({r.get("raridades", "") for r in registros if r.get("raridades")}),
            "status": sorted({r.get("status", "") for r in registros if r.get("status")}),
        }
        with get_conn() as conn:
            col_id, col_slug = resolver_colecao(conn)
            conn.execute(
                "UPDATE colecoes SET opcoes_json = ? WHERE id = ?",
                (json.dumps(opcoes, ensure_ascii=False), col_id),
            )
        return {
            "tipo": "OPCOES",
            "colecao_id": col_id,
            "colecao_slug": col_slug,
            "mensagem": f"Opções de dropdown salvas para {col_slug}.",
            "opcoes": opcoes,
        }

    # 2) Arquivo de ESTOQUE CADASTRADO (gera preview de conciliação/Diff em múltiplas fases)
    if "quantidade_cadastrada" in hset or "idestoque" in hset:
        with get_conn() as conn:
            col_id, col_slug = resolver_colecao(conn)
            locais = conn.execute(
                """
                SELECT e.*, cat.idproduto, cat.codigo, cat.nome, cat.min_preco_centavos, cat.med_preco_centavos
                FROM estoque_itens e
                JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
                WHERE cat.colecao_id = ?
                """,
                (col_id,),
            ).fetchall()
            locais_list = [dict(r) for r in locais]

            itens_csv = []
            for reg in registros:
                itens_csv.append(
                    {
                        "id_est": reg.get("idestoque", ""),
                        "id_prod": reg.get("idproduto", ""),
                        "cod": reg.get("codigo", ""),
                        "nome": reg.get("nome", ""),
                        "idioma": reg.get("idioma", ""),
                        "qualidade": reg.get("qualidade", ""),
                        "raridade": reg.get("raridade", ""),
                        "status": reg.get("status", ""),
                        "qtd_myp": parse_int(reg.get("quantidade_cadastrada") or reg.get("quantidade"), 0),
                        "preco_myp": parse_centavos(reg.get("preco_cadastrado") or reg.get("preco")),
                        "min_p": parse_centavos(reg.get("min_preco_tela") or reg.get("min_preco")),
                        "med_p": parse_centavos(reg.get("med_preco_tela") or reg.get("med_preco")),
                    }
                )

            def mesma_variante(loc, csv_it) -> bool:
                return (
                    loc["idproduto"] == csv_it["id_prod"]
                    and loc["idioma"].strip().lower() == csv_it["idioma"].strip().lower()
                    and loc["qualidade"].strip().lower() == csv_it["qualidade"].strip().lower()
                    and loc["raridade"].strip().lower() == csv_it["raridade"].strip().lower()
                )

            pareamento: list[dict | None] = [None] * len(itens_csv)
            usados_ids = set()

            # Fase 1: mesmo idestoque E mesma variante
            for idx, it in enumerate(itens_csv):
                if not it["id_est"]:
                    continue
                m = next((x for x in locais_list if x["id"] not in usados_ids and x["idestoque_myp"] == it["id_est"] and mesma_variante(x, it)), None)
                if m:
                    pareamento[idx] = m
                    usados_ids.add(m["id"])

            # Fase 2: mesma variante exata (priorizando linhas com estoque > 0; absorve troca de idestoque)
            for idx, it in enumerate(itens_csv):
                if pareamento[idx] is not None or not it["id_prod"]:
                    continue
                m = next((x for x in locais_list if x["id"] not in usados_ids and x["quantidade"] > 0 and mesma_variante(x, it)), None)
                if not m:
                    m = next((x for x in locais_list if x["id"] not in usados_ids and mesma_variante(x, it)), None)
                if m:
                    pareamento[idx] = m
                    usados_ids.add(m["id"])

            # Fase 3: mesmo idestoque (caso a variante tenha sido editada diretamente no MYP)
            for idx, it in enumerate(itens_csv):
                if pareamento[idx] is not None or not it["id_est"]:
                    continue
                m = next((x for x in locais_list if x["id"] not in usados_ids and x["idestoque_myp"] == it["id_est"]), None)
                if m:
                    pareamento[idx] = m
                    usados_ids.add(m["id"])

            # Fase 4: reaproveita linha base zerada do mesmo idproduto
            for idx, it in enumerate(itens_csv):
                if pareamento[idx] is not None or not it["id_prod"]:
                    continue
                m = next((x for x in locais_list if x["id"] not in usados_ids and x["idproduto"] == it["id_prod"] and x["quantidade"] == 0), None)
                if m:
                    pareamento[idx] = m
                    usados_ids.add(m["id"])

            diffs = []
            for it, match in zip(itens_csv, pareamento):
                if not match:
                    diffs.append(
                        {
                            "status_diff": "NOVO_NO_MYP",
                            "acao_sugerida": "criar",
                            "estoque_item_id": None,
                            "idestoque_myp": it["id_est"],
                            "idproduto": it["id_prod"],
                            "codigo": it["cod"],
                            "nome": it["nome"],
                            "idioma": it["idioma"],
                            "qualidade": it["qualidade"],
                            "raridade": it["raridade"],
                            "status": it["status"],
                            "qtd_local": 0,
                            "preco_local": None,
                            "qtd_myp": it["qtd_myp"],
                            "preco_myp": it["preco_myp"],
                            "min_preco_centavos": it["min_p"],
                            "med_preco_centavos": it["med_p"],
                        }
                    )
                else:
                    igual = (
                        match["quantidade"] == it["qtd_myp"]
                        and match["preco_venda_centavos"] == it["preco_myp"]
                        and mesma_variante(match, it)
                    )
                    diffs.append(
                        {
                            "status_diff": "IGUAL" if igual else "DIVERGENTE",
                            "acao_sugerida": "vincular_id" if igual else "atualizar_local",
                            "estoque_item_id": match["id"],
                            "idestoque_myp": it["id_est"],
                            "idproduto": it["id_prod"],
                            "codigo": it["cod"] or match["codigo"],
                            "nome": it["nome"] or match["nome"],
                            "idioma": it["idioma"] or match["idioma"],
                            "qualidade": it["qualidade"] or match["qualidade"],
                            "raridade": it["raridade"] or match["raridade"],
                            "status": it["status"] or match["status"],
                            "qtd_local": match["quantidade"],
                            "preco_local": match["preco_venda_centavos"],
                            "qtd_myp": it["qtd_myp"],
                            "preco_myp": it["preco_myp"],
                            "min_preco_centavos": it["min_p"],
                            "med_preco_centavos": it["med_p"],
                        }
                    )

            for loc in locais_list:
                if loc["id"] not in usados_ids and loc["quantidade"] > 0:
                    diffs.append(
                        {
                            "status_diff": "SOMENTE_LOCAL",
                            "acao_sugerida": "zerar_local",
                            "estoque_item_id": loc["id"],
                            "idestoque_myp": loc["idestoque_myp"],
                            "idproduto": loc["idproduto"],
                            "codigo": loc["codigo"],
                            "nome": loc["nome"],
                            "idioma": loc["idioma"],
                            "qualidade": loc["qualidade"],
                            "raridade": loc["raridade"],
                            "status": loc["status"],
                            "qtd_local": loc["quantidade"],
                            "preco_local": loc["preco_venda_centavos"],
                            "qtd_myp": 0,
                            "preco_myp": None,
                            "min_preco_centavos": loc["min_preco_centavos"],
                            "med_preco_centavos": loc["med_preco_centavos"],
                        }
                    )

        return {
            "tipo": "ESTOQUE_DIFF",
            "colecao_id": col_id,
            "colecao_slug": col_slug,
            "diffs": diffs,
        }

    # 3) Arquivo de CATÁLOGO DA COLEÇÃO
    if {"idproduto", "codigo", "nome"}.issubset(hset):
        novas = 0
        atualizadas = 0
        agora = agora_iso()
        with get_conn() as conn:
            col_id, col_slug = resolver_colecao(conn)
            conn.execute("UPDATE colecoes SET ultima_cotacao_em = ? WHERE id = ?", (agora, col_id))
            for reg in registros:
                id_prod = reg.get("idproduto", "")
                if not id_prod:
                    continue
                cod = reg.get("codigo", "")
                nome = reg.get("nome", "")
                qtd_merc = parse_int(reg.get("qtd_mercado"), 0)
                min_p = parse_centavos(reg.get("min_preco"))
                med_p = parse_centavos(reg.get("med_preco"))

                existente = conn.execute(
                    "SELECT id FROM catalogo_cartas WHERE colecao_id = ? AND idproduto = ?",
                    (col_id, id_prod),
                ).fetchone()

                if existente:
                    cat_id = existente["id"]
                    conn.execute(
                        """
                        UPDATE catalogo_cartas
                        SET codigo = ?, nome = ?, qtd_mercado = ?, min_preco_centavos = ?, med_preco_centavos = ?, atualizado_em = ?
                        WHERE id = ?
                        """,
                        (cod, nome, qtd_merc, min_p, med_p, agora, cat_id),
                    )
                    atualizadas += 1
                else:
                    cur = conn.execute(
                        """
                        INSERT INTO catalogo_cartas (colecao_id, idproduto, codigo, nome, qtd_mercado, min_preco_centavos, med_preco_centavos, atualizado_em)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (col_id, id_prod, cod, nome, qtd_merc, min_p, med_p, agora),
                    )
                    cat_id = cur.lastrowid
                    novas += 1

                tem_est = conn.execute("SELECT id FROM estoque_itens WHERE catalogo_id = ? LIMIT 1", (cat_id,)).fetchone()
                if not tem_est:
                    conn.execute(
                        """
                        INSERT INTO estoque_itens (catalogo_id, idioma, qualidade, raridade, status, quantidade, sincronizado_myp, atualizado_em)
                        VALUES (?, ?, ?, ?, ?, 0, 1, ?)
                        """,
                        (
                            cat_id,
                            reg.get("idioma", ""),
                            reg.get("qualidade", ""),
                            reg.get("raridade", ""),
                            reg.get("status", ""),
                            agora,
                        ),
                    )

        return {
            "tipo": "CATALOGO",
            "colecao_id": col_id,
            "colecao_slug": col_slug,
            "mensagem": f"Catálogo '{col_slug}' importado: {novas} novas cartas, {atualizadas} cotações atualizadas.",
        }

    raise HTTPException(400, "Cabeçalho CSV não reconhecido como Catálogo, Opções, Estoque MYP ou Yugipedia.")


@app.post("/api/importar/yugipedia/aplicar")
def aplicar_yugipedia(payload: AplicarYugipediaPayload):
    agora = agora_iso()
    aplicados = 0
    linhas_atualizadas = 0

    with get_conn() as conn:
        for it in payload.itens:
            rars_limpas = [r.strip() for r in it.raridades_possiveis if r and r.strip()]
            padrao = (it.raridade_padrao or (rars_limpas[0] if rars_limpas else "")).strip()
            if padrao and padrao not in rars_limpas:
                rars_limpas.insert(0, padrao)

            conn.execute(
                "UPDATE catalogo_cartas SET raridades_possiveis_json = ?, atualizado_em = ? WHERE id = ? AND colecao_id = ?",
                (json.dumps(rars_limpas, ensure_ascii=False), agora, it.catalogo_id, payload.colecao_id),
            )
            aplicados += 1

            if it.atualizar_linhas_estoque and padrao:
                cur = conn.execute(
                    """
                    UPDATE estoque_itens
                    SET raridade = ?, atualizado_em = ?
                    WHERE catalogo_id = ? AND ja_no_myp = 0
                    """,
                    (padrao, agora, it.catalogo_id),
                )
                linhas_atualizadas += cur.rowcount

    return {"aplicados": aplicados, "linhas_atualizadas": linhas_atualizadas}


@app.post("/api/importar/estoque/aplicar")
def aplicar_conciliacao(payload: AplicarConciliacaoPayload):
    agora = agora_iso()
    aplicados = 0
    with get_conn() as conn:
        for item in payload.itens:
            if item.acao == "criar":
                cat = conn.execute(
                    "SELECT id FROM catalogo_cartas WHERE colecao_id = ? AND idproduto = ?",
                    (payload.colecao_id, item.idproduto),
                ).fetchone()
                if cat:
                    cat_id = cat["id"]
                    if item.min_preco_centavos is not None or item.med_preco_centavos is not None:
                        conn.execute(
                            "UPDATE catalogo_cartas SET min_preco_centavos = COALESCE(?, min_preco_centavos), med_preco_centavos = COALESCE(?, med_preco_centavos), atualizado_em = ? WHERE id = ?",
                            (item.min_preco_centavos, item.med_preco_centavos, agora, cat_id),
                        )
                else:
                    cur = conn.execute(
                        """
                        INSERT INTO catalogo_cartas (colecao_id, idproduto, codigo, nome, min_preco_centavos, med_preco_centavos, atualizado_em)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (payload.colecao_id, item.idproduto, item.codigo, item.nome, item.min_preco_centavos, item.med_preco_centavos, agora),
                    )
                    cat_id = cur.lastrowid

                conn.execute(
                    """
                    INSERT INTO estoque_itens (catalogo_id, idestoque_myp, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, ja_no_myp, sincronizado_myp, atualizado_em)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 1, ?)
                    """,
                    (cat_id, item.idestoque_myp, item.idioma, item.qualidade, item.raridade, item.status, item.quantidade, item.preco_centavos, agora),
                )
                aplicados += 1

            elif item.acao == "atualizar_local" and item.estoque_item_id:
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET idestoque_myp = ?, idioma = ?, qualidade = ?, raridade = ?, status = ?,
                        quantidade = ?, preco_venda_centavos = ?, ja_no_myp = 1, sincronizado_myp = 1, atualizado_em = ?
                    WHERE id = ?
                    """,
                    (
                        item.idestoque_myp, item.idioma, item.qualidade, item.raridade, item.status,
                        item.quantidade, item.preco_centavos, agora, item.estoque_item_id,
                    ),
                )
                aplicados += 1

            elif item.acao == "vincular_id" and item.estoque_item_id:
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET idestoque_myp = ?, ja_no_myp = 1, sincronizado_myp = 1, atualizado_em = ?
                    WHERE id = ?
                    """,
                    (item.idestoque_myp, agora, item.estoque_item_id),
                )
                aplicados += 1

            elif item.acao == "zerar_local" and item.estoque_item_id:
                conn.execute(
                    """
                    UPDATE estoque_itens
                    SET quantidade = 0, idestoque_myp = '', ja_no_myp = 0, sincronizado_myp = 1, atualizado_em = ?
                    WHERE id = ?
                    """,
                    (agora, item.estoque_item_id),
                )
                aplicados += 1

    return {"aplicados": aplicados}


# ---------------- Estoque por Coleção & Precificação ----------------

@app.get("/api/colecoes/{colecao_id}/itens")
def listar_itens_colecao(colecao_id: int):
    with get_conn() as conn:
        col = conn.execute("SELECT * FROM colecoes WHERE id = ?", (colecao_id,)).fetchone()
        if not col:
            raise HTTPException(404, "Coleção não encontrada.")
        itens = conn.execute(
            """
            SELECT
                e.id,
                e.catalogo_id,
                e.idestoque_myp,
                e.idioma,
                e.qualidade,
                e.raridade,
                e.status,
                e.quantidade,
                e.preco_venda_centavos,
                e.observacao,
                e.precificado_auto,
                e.ja_no_myp,
                e.sincronizado_myp,
                cat.idproduto,
                cat.codigo,
                cat.nome,
                cat.qtd_mercado,
                cat.min_preco_centavos,
                cat.med_preco_centavos,
                cat.raridades_possiveis_json
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            WHERE cat.colecao_id = ?
            ORDER BY cat.codigo ASC, e.id ASC
            """,
            (colecao_id,),
        ).fetchall()
        col_dict = dict(col)
        col_dict["opcoes"] = json.loads(col_dict.get("opcoes_json") or "{}")
        itens_out = []
        for r in itens:
            d = dict(r)
            d["raridades_possiveis"] = json.loads(d.pop("raridades_possiveis_json", "[]") or "[]")
            itens_out.append(d)
        return {"colecao": col_dict, "itens": itens_out}


@app.post("/api/estoque")
def criar_variante(body: NovaVariante):
    agora = agora_iso()
    pendente = 0 if body.quantidade > 0 else 1
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO estoque_itens (catalogo_id, idioma, qualidade, raridade, status, quantidade, preco_venda_centavos, observacao, sincronizado_myp, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                body.catalogo_id, body.idioma, body.qualidade, body.raridade, body.status,
                max(0, body.quantidade), body.preco_venda_centavos, body.observacao, pendente, agora,
            ),
        )
        return {"id": cur.lastrowid}


@app.patch("/api/estoque/{item_id}")
def atualizar_estoque(item_id: int, body: EstoqueUpdate):
    with get_conn() as conn:
        atual = conn.execute("SELECT * FROM estoque_itens WHERE id = ?", (item_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Item não encontrado.")

        campos = []
        valores = []
        alterou_myp = False

        for attr in ("idioma", "qualidade", "raridade", "status"):
            val = getattr(body, attr)
            if val is not None and val != atual[attr]:
                campos.append(f"{attr} = ?")
                valores.append(val)
                alterou_myp = True

        if body.quantidade is not None:
            qtd = max(0, body.quantidade)
            if qtd != atual["quantidade"]:
                campos.append("quantidade = ?")
                valores.append(qtd)
                if qtd > 0 or atual["ja_no_myp"] == 1:
                    alterou_myp = True

        if body.limpar_preco:
            campos.append("preco_venda_centavos = NULL")
            campos.append("precificado_auto = 0")
            alterou_myp = True
        elif body.preco_venda_centavos is not None:
            if body.preco_venda_centavos != atual["preco_venda_centavos"]:
                campos.append("preco_venda_centavos = ?")
                valores.append(body.preco_venda_centavos if body.preco_venda_centavos > 0 else None)
                campos.append("precificado_auto = 0")
                alterou_myp = True

        if body.observacao is not None and body.observacao != atual["observacao"]:
            campos.append("observacao = ?")
            valores.append(body.observacao)

        if alterou_myp:
            campos.append("sincronizado_myp = 0")

        if campos:
            campos.append("atualizado_em = ?")
            valores.append(agora_iso())
            valores.append(item_id)
            conn.execute(f"UPDATE estoque_itens SET {', '.join(campos)} WHERE id = ?", valores)

        novo = conn.execute("SELECT * FROM estoque_itens WHERE id = ?", (item_id,)).fetchone()
        return dict(novo)


@app.delete("/api/estoque/{item_id}")
def deletar_variante(item_id: int):
    with get_conn() as conn:
        item = conn.execute("SELECT catalogo_id FROM estoque_itens WHERE id = ?", (item_id,)).fetchone()
        if not item:
            raise HTTPException(404, "Item não encontrado.")
        total_vars = conn.execute("SELECT COUNT(*) FROM estoque_itens WHERE catalogo_id = ?", (item["catalogo_id"],)).fetchone()[0]
        if total_vars <= 1:
            raise HTTPException(400, "Mantenha ao menos uma linha base da carta; apenas zere a quantidade se não possuir estoque.")
        conn.execute("DELETE FROM estoque_itens WHERE id = ?", (item_id,))
        return {"ok": True}


@app.post("/api/colecoes/{colecao_id}/precificar-lote")
def precificar_lote(colecao_id: int, body: PrecificacaoLote):
    fator = Decimal("1") + (Decimal(str(body.percentual)) / Decimal("100"))
    col_ref = "min_preco_centavos" if body.base == "min" else "med_preco_centavos"
    agora = agora_iso()
    atualizados = 0
    sem_referencia = 0

    with get_conn() as conn:
        sql = f"""
            SELECT e.id, e.preco_venda_centavos, cat.{col_ref} AS ref_preco
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            WHERE cat.colecao_id = ? AND e.quantidade > 0
        """
        if body.escopo == "sem_preco":
            sql += " AND (e.preco_venda_centavos IS NULL OR e.preco_venda_centavos <= 0)"

        rows = conn.execute(sql, (colecao_id,)).fetchall()
        for r in rows:
            ref = r["ref_preco"]
            if not ref or ref <= 0:
                sem_referencia += 1
                continue
            novo = int((Decimal(ref) * fator).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            if body.arredondamento_centavos > 0:
                step = body.arredondamento_centavos
                novo = int(((novo + step // 2) // step) * step)
            if body.piso_centavos > 0 and novo < body.piso_centavos:
                novo = body.piso_centavos

            conn.execute(
                """
                UPDATE estoque_itens
                SET preco_venda_centavos = ?, precificado_auto = 1, sincronizado_myp = 0, atualizado_em = ?
                WHERE id = ?
                """,
                (novo, agora, r["id"]),
            )
            atualizados += 1

    return {"atualizados": atualizados, "sem_referencia": sem_referencia}


@app.get("/api/colecoes/{colecao_id}/exportar-myp")
def exportar_myp(colecao_id: int, modo: str = Query("pendentes")):
    with get_conn() as conn:
        col = conn.execute("SELECT nome_slug FROM colecoes WHERE id = ?", (colecao_id,)).fetchone()
        if not col:
            raise HTTPException(404, "Coleção não encontrada.")

        if modo == "todos":
            where = "cat.colecao_id = ? AND ((e.quantidade > 0 AND e.preco_venda_centavos > 0) OR (e.quantidade = 0 AND e.ja_no_myp = 1 AND e.sincronizado_myp = 0))"
        else:
            where = "cat.colecao_id = ? AND e.sincronizado_myp = 0 AND ((e.quantidade > 0 AND e.preco_venda_centavos > 0) OR (e.quantidade = 0 AND e.ja_no_myp = 1))"

        rows = conn.execute(
            f"""
            SELECT e.*, cat.idproduto, cat.codigo, cat.nome
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            WHERE {where}
            ORDER BY cat.codigo ASC, e.id ASC
            """,
            (colecao_id,),
        ).fetchall()

        if not rows:
            raise HTTPException(400, "Nenhum item pronto para exportação neste modo (verifique se há cartas sem preço definido).")

        buf = io.StringIO()
        buf.write("\ufeff")
        writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
        writer.writerow(["item_id_local", "idestoque", "idproduto", "codigo", "nome", "idioma", "qualidade", "raridade", "status", "quantidade", "preco", "acao"])
        for r in rows:
            acao = "ZERAR" if r["quantidade"] == 0 else "ATUALIZAR"
            writer.writerow([
                r["id"],
                r["idestoque_myp"] or "",
                r["idproduto"],
                r["codigo"],
                r["nome"],
                r["idioma"],
                r["qualidade"],
                r["raridade"],
                r["status"],
                r["quantidade"],
                "" if acao == "ZERAR" else format_csv_preco(r["preco_venda_centavos"]),
                acao,
            ])

        data_str = datetime.now().strftime("%Y-%m-%d")
        filename = f"upload_myp_{col['nome_slug']}_{modo}_{data_str}.csv"
        return StreamingResponse(
            iter([buf.getvalue().encode("utf-8")]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )


@app.post("/api/colecoes/{colecao_id}/marcar-sincronizado")
def marcar_sincronizado(colecao_id: int):
    agora = agora_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE estoque_itens
            SET ja_no_myp = CASE WHEN quantidade > 0 THEN 1 ELSE 0 END,
                idestoque_myp = CASE WHEN quantidade = 0 THEN '' ELSE idestoque_myp END,
                sincronizado_myp = 1,
                atualizado_em = ?
            WHERE catalogo_id IN (SELECT id FROM catalogo_cartas WHERE colecao_id = ?)
              AND sincronizado_myp = 0
              AND ((quantidade > 0 AND preco_venda_centavos > 0) OR quantidade = 0)
            """,
            (agora, colecao_id),
        )
    return {"ok": True}

@app.get("/api/sync-logs")
def listar_sync_logs():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.*, c.nome_exibicao AS colecao_nome
            FROM sync_logs s
            LEFT JOIN colecoes c ON c.id = s.colecao_id
            ORDER BY s.id DESC
            LIMIT 30
            """
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["detalhes"] = json.loads(d.pop("detalhes_json", "[]") or "[]")
            out.append(d)
        return out

@app.get("/api/estoque/busca")
def buscar_estoque_disponivel(q: str = ""):
    termo = f"%{q.strip()}%"
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                e.id, e.quantidade, e.preco_venda_centavos, e.idioma, e.qualidade, e.raridade, e.observacao,
                cat.codigo, cat.nome, c.nome_exibicao AS colecao
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            JOIN colecoes c ON c.id = cat.colecao_id
            WHERE e.quantidade > 0
              AND (cat.nome LIKE ? OR cat.codigo LIKE ? OR e.observacao LIKE ? OR c.nome_exibicao LIKE ?)
            ORDER BY cat.nome ASC
            LIMIT 40
            """,
            (termo, termo, termo, termo),
        ).fetchall()
        return [dict(r) for r in rows]


# ---------------- Clientes ----------------

@app.get("/api/clientes")
def listar_clientes(q: str = ""):
    termo = f"%{q.strip()}%"
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                c.*,
                COUNT(v.id) AS qtd_compras,
                COALESCE(SUM(v.subtotal_cartas_centavos - v.desconto_centavos), 0) AS total_comprado_centavos,
                COALESCE(SUM(CASE WHEN v.status_pagamento = 'PENDENTE' THEN v.liquido_centavos ELSE 0 END), 0) AS total_pendente_centavos,
                MAX(v.data) AS ultima_compra
            FROM clientes c
            LEFT JOIN vendas v ON v.cliente_id = c.id
            WHERE (? = '%%')
               OR c.nome LIKE ?
               OR c.apelido_myp LIKE ?
               OR c.whatsapp LIKE ?
               OR c.cidade LIKE ?
               OR c.observacao LIKE ?
            GROUP BY c.id
            ORDER BY c.nome ASC
            """,
            (termo, termo, termo, termo, termo, termo),
        ).fetchall()
        return [dict(r) for r in rows]


@app.post("/api/clientes")
def criar_cliente(body: ClienteIn):
    nome = body.nome.strip()
    if not nome:
        raise HTTPException(400, "Informe o nome do cliente.")
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO clientes (nome, apelido_myp, whatsapp, cidade, observacao, criado_em)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (nome, body.apelido_myp.strip(), body.whatsapp.strip(), body.cidade.strip(), body.observacao.strip(), agora_iso()),
        )
        novo = conn.execute("SELECT * FROM clientes WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(novo)


@app.patch("/api/clientes/{cliente_id}")
def atualizar_cliente(cliente_id: int, body: ClienteIn):
    nome = body.nome.strip()
    if not nome:
        raise HTTPException(400, "Informe o nome do cliente.")
    with get_conn() as conn:
        existe = conn.execute("SELECT id FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        if not existe:
            raise HTTPException(404, "Cliente não encontrado.")
        conn.execute(
            """
            UPDATE clientes
            SET nome = ?, apelido_myp = ?, whatsapp = ?, cidade = ?, observacao = ?
            WHERE id = ?
            """,
            (nome, body.apelido_myp.strip(), body.whatsapp.strip(), body.cidade.strip(), body.observacao.strip(), cliente_id),
        )
        conn.execute("UPDATE vendas SET comprador = ? WHERE cliente_id = ?", (nome, cliente_id))
        atualizado = conn.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        return dict(atualizado)


@app.delete("/api/clientes/{cliente_id}")
def excluir_cliente(cliente_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM clientes WHERE id = ?", (cliente_id,))
    return {"ok": True}


# ---------------- Vendas ----------------

def consultar_vendas_filtradas(
    conn,
    q: str = "",
    canal: str = "",
    status_pagamento: str = "",
    cliente_id: str = "",
    data_ini: str = "",
    data_fim: str = "",
) -> tuple[list[dict], dict]:
    condicoes = ["1=1"]
    params: list = []

    if canal:
        condicoes.append("v.canal = ?")
        params.append(canal)
    if status_pagamento:
        condicoes.append("v.status_pagamento = ?")
        params.append(status_pagamento)
    if cliente_id.strip().isdigit():
        condicoes.append("v.cliente_id = ?")
        params.append(int(cliente_id))
    if data_ini:
        condicoes.append("v.data >= ?")
        params.append(data_ini)
    if data_fim:
        condicoes.append("v.data <= ?")
        params.append(data_fim)
    if q.strip():
        termo = f"%{q.strip()}%"
        condicoes.append(
            """(
                CAST(v.id AS TEXT) LIKE ?
                OR COALESCE(c.nome, v.comprador, '') LIKE ?
                OR COALESCE(c.apelido_myp, '') LIKE ?
                OR COALESCE(c.whatsapp, '') LIKE ?
                OR COALESCE(v.observacao, '') LIKE ?
                OR EXISTS (
                    SELECT 1 FROM venda_itens vi
                    WHERE vi.venda_id = v.id
                      AND (vi.codigo_snapshot LIKE ? OR vi.nome_snapshot LIKE ?)
                )
            )"""
        )
        params.extend([termo, termo, termo, termo, termo, termo, termo])

    sql = f"""
        SELECT
            v.*,
            COALESCE(c.nome, v.comprador, '') AS cliente_nome,
            COALESCE(c.apelido_myp, '') AS cliente_apelido,
            COALESCE(c.whatsapp, '') AS cliente_whatsapp,
            COALESCE(c.cidade, '') AS cliente_cidade
        FROM vendas v
        LEFT JOIN clientes c ON c.id = v.cliente_id
        WHERE {' AND '.join(condicoes)}
        ORDER BY v.data DESC, v.id DESC
        LIMIT 300
    """
    vendas_rows = conn.execute(sql, params).fetchall()
    res = []
    resumo = {
        "qtd_vendas": 0,
        "qtd_cartas": 0,
        "bruto_total": 0,
        "liquido_total": 0,
        "pendente_total": 0,
    }

    for v in vendas_rows:
        vd = dict(v)
        itens = conn.execute("SELECT * FROM venda_itens WHERE venda_id = ? ORDER BY id ASC", (v["id"],)).fetchall()
        vd["itens"] = [dict(i) for i in itens]
        qtd_cartas = sum(i["quantidade"] for i in vd["itens"])
        vd["qtd_cartas"] = qtd_cartas
        bruto_venda = (vd["subtotal_cartas_centavos"] or 0) - (vd["desconto_centavos"] or 0)
        vd["bruto_final_centavos"] = bruto_venda

        resumo["qtd_vendas"] += 1
        resumo["qtd_cartas"] += qtd_cartas
        resumo["bruto_total"] += bruto_venda
        resumo["liquido_total"] += vd["liquido_centavos"] or 0
        if vd.get("status_pagamento") == "PENDENTE":
            resumo["pendente_total"] += vd["liquido_centavos"] or 0
        res.append(vd)

    return res, resumo


@app.get("/api/vendas")
def listar_vendas(
    q: str = "",
    canal: str = "",
    status_pagamento: str = "",
    cliente_id: str = "",
    data_ini: str = "",
    data_fim: str = "",
):
    with get_conn() as conn:
        vendas, resumo = consultar_vendas_filtradas(conn, q, canal, status_pagamento, cliente_id, data_ini, data_fim)
        return {"vendas": vendas, "resumo": resumo}


@app.get("/api/vendas/exportar-csv")
def exportar_vendas_csv(
    q: str = "",
    canal: str = "",
    status_pagamento: str = "",
    cliente_id: str = "",
    data_ini: str = "",
    data_fim: str = "",
):
    with get_conn() as conn:
        vendas, _ = consultar_vendas_filtradas(conn, q, canal, status_pagamento, cliente_id, data_ini, data_fim)

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    writer.writerow([
        "id_venda", "data", "canal", "cliente", "forma_pagamento", "status_pagamento",
        "qtd_cartas", "subtotal", "desconto", "bruto_final", "taxa_myp",
        "frete_recebido", "frete_pago", "embalagem", "liquido", "observacao", "itens"
    ])
    for v in vendas:
        itens_txt = " | ".join(
            f"{i['quantidade']}x {i['codigo_snapshot']} {i['nome_snapshot']} ({format_csv_preco(i['preco_unitario_centavos'])})"
            for i in v["itens"]
        )
        writer.writerow([
            v["id"], v["data"], v["canal"], v["cliente_nome"], v["forma_pagamento"], v["status_pagamento"],
            v["qtd_cartas"],
            format_csv_preco(v["subtotal_cartas_centavos"]),
            format_csv_preco(v["desconto_centavos"]) or "0,00",
            format_csv_preco(v["bruto_final_centavos"]),
            format_csv_preco(v["taxa_myp_centavos"]) or "0,00",
            format_csv_preco(v["frete_recebido_centavos"]) or "0,00",
            format_csv_preco(v["frete_custo_real_centavos"]) or "0,00",
            format_csv_preco(v["custo_embalagem_centavos"]) or "0,00",
            format_csv_preco(v["liquido_centavos"]) or "0,00",
            v["observacao"] or "",
            itens_txt,
        ])

    stamp = datetime.now().strftime("%Y-%m-%d")
    return StreamingResponse(
        iter([buf.getvalue().encode("utf-8")]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="vendas_ygo_{stamp}.csv"'},
    )


@app.post("/api/vendas")
def criar_venda(body: VendaCreate):
    if not body.itens:
        raise HTTPException(400, "Adicione ao menos uma carta na venda.")

    agora = agora_iso()
    with get_conn() as conn:
        cliente_id = body.cliente_id
        comprador_nome = body.comprador.strip()

        if cliente_id:
            cli = conn.execute("SELECT id, nome FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
            if not cli:
                raise HTTPException(404, "Cliente selecionado não encontrado.")
            comprador_nome = cli["nome"]
        elif comprador_nome:
            cli = conn.execute("SELECT id, nome FROM clientes WHERE LOWER(nome) = LOWER(?)", (comprador_nome,)).fetchone()
            if cli:
                cliente_id = cli["id"]
                comprador_nome = cli["nome"]
            elif body.salvar_cliente_novo:
                cur_cli = conn.execute(
                    "INSERT INTO clientes (nome, criado_em) VALUES (?, ?)",
                    (comprador_nome, agora),
                )
                cliente_id = cur_cli.lastrowid

        subtotal = 0
        snapshots = []
        for it in body.itens:
            if it.quantidade <= 0:
                raise HTTPException(400, "Quantidade da venda deve ser maior que zero.")
            est = conn.execute(
                """
                SELECT e.*, cat.codigo, cat.nome
                FROM estoque_itens e
                JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
                WHERE e.id = ?
                """,
                (it.estoque_item_id,),
            ).fetchone()
            if not est:
                raise HTTPException(404, f"Item de estoque {it.estoque_item_id} não encontrado.")
            if est["quantidade"] < it.quantidade:
                raise HTTPException(400, f"Estoque insuficiente para {est['codigo']} ({est['nome']}). Disponível: {est['quantidade']}.")

            subtotal += it.quantidade * it.preco_unitario_centavos
            variante = " / ".join(filter(None, [est["idioma"], est["qualidade"], est["raridade"]]))
            snapshots.append((est, it, variante))

        desconto = max(0, body.desconto_centavos)
        saldo_frete = body.frete_recebido_centavos - body.frete_custo_real_centavos - body.custo_embalagem_centavos
        liquido = subtotal - desconto - body.taxa_myp_centavos + saldo_frete

        cur = conn.execute(
            """
            INSERT INTO vendas (
                data, canal, cliente_id, comprador, subtotal_cartas_centavos, desconto_centavos,
                forma_pagamento, status_pagamento, taxa_myp_centavos,
                frete_recebido_centavos, frete_custo_real_centavos, custo_embalagem_centavos,
                liquido_centavos, observacao
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                body.data, body.canal, cliente_id, comprador_nome, subtotal, desconto,
                body.forma_pagamento, body.status_pagamento, body.taxa_myp_centavos,
                body.frete_recebido_centavos, body.frete_custo_real_centavos,
                body.custo_embalagem_centavos, liquido, body.observacao.strip(),
            ),
        )
        venda_id = cur.lastrowid

        for est, it, variante in snapshots:
            conn.execute(
                """
                INSERT INTO venda_itens (venda_id, estoque_item_id, codigo_snapshot, nome_snapshot, variante_snapshot, quantidade, preco_unitario_centavos)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (venda_id, est["id"], est["codigo"], est["nome"], variante, it.quantidade, it.preco_unitario_centavos),
            )
            nova_qtd = est["quantidade"] - it.quantidade
            if body.marcar_pendente_myp and (nova_qtd > 0 or est["ja_no_myp"] == 1):
                conn.execute(
                    "UPDATE estoque_itens SET quantidade = ?, sincronizado_myp = 0, atualizado_em = ? WHERE id = ?",
                    (nova_qtd, agora, est["id"]),
                )
            else:
                conn.execute(
                    "UPDATE estoque_itens SET quantidade = ?, atualizado_em = ? WHERE id = ?",
                    (nova_qtd, agora, est["id"]),
                )

    return {"id": venda_id, "liquido_centavos": liquido}


@app.patch("/api/vendas/{venda_id}")
def atualizar_venda(venda_id: int, body: VendaUpdate):
    with get_conn() as conn:
        atual = conn.execute("SELECT * FROM vendas WHERE id = ?", (venda_id,)).fetchone()
        if not atual:
            raise HTTPException(404, "Venda não encontrada.")

        campos = []
        valores = []
        if body.status_pagamento is not None:
            campos.append("status_pagamento = ?")
            valores.append(body.status_pagamento)
        if body.forma_pagamento is not None:
            campos.append("forma_pagamento = ?")
            valores.append(body.forma_pagamento)
        if body.observacao is not None:
            campos.append("observacao = ?")
            valores.append(body.observacao.strip())
        if body.cliente_id is not None:
            if body.cliente_id == 0:
                campos.append("cliente_id = NULL")
            else:
                cli = conn.execute("SELECT id, nome FROM clientes WHERE id = ?", (body.cliente_id,)).fetchone()
                if not cli:
                    raise HTTPException(404, "Cliente não encontrado.")
                campos.append("cliente_id = ?")
                valores.append(cli["id"])
                campos.append("comprador = ?")
                valores.append(cli["nome"])
        elif body.comprador is not None:
            campos.append("comprador = ?")
            valores.append(body.comprador.strip())

        if campos:
            valores.append(venda_id)
            conn.execute(f"UPDATE vendas SET {', '.join(campos)} WHERE id = ?", valores)

        return {"ok": True}


@app.delete("/api/vendas/{venda_id}")
def excluir_venda(venda_id: int):
    agora = agora_iso()
    with get_conn() as conn:
        venda = conn.execute("SELECT * FROM vendas WHERE id = ?", (venda_id,)).fetchone()
        if not venda:
            raise HTTPException(404, "Venda não encontrada.")
        itens = conn.execute("SELECT * FROM venda_itens WHERE venda_id = ?", (venda_id,)).fetchall()
        for it in itens:
            if it["estoque_item_id"]:
                conn.execute(
                    "UPDATE estoque_itens SET quantidade = quantidade + ?, sincronizado_myp = 0, atualizado_em = ? WHERE id = ?",
                    (it["quantidade"], agora, it["estoque_item_id"]),
                )
        conn.execute("DELETE FROM vendas WHERE id = ?", (venda_id,))
    return {"ok": True}


# ---------------- Compras & Despesas ----------------

@app.get("/api/compras")
def listar_compras():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT cp.*, c.nome_exibicao AS colecao_nome
            FROM compras_lotes cp
            LEFT JOIN colecoes c ON c.id = cp.colecao_id
            ORDER BY cp.data DESC, cp.id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


@app.post("/api/compras")
def criar_compra(body: CompraCreate):
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO compras_lotes (data, tipo, descricao, colecao_id, valor_total_centavos, observacao) VALUES (?, ?, ?, ?, ?, ?)",
            (body.data, body.tipo, body.descricao, body.colecao_id, body.valor_total_centavos, body.observacao),
        )
        return {"id": cur.lastrowid}


@app.delete("/api/compras/{compra_id}")
def excluir_compra(compra_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM compras_lotes WHERE id = ?", (compra_id,))
    return {"ok": True}


@app.get("/api/despesas")
def listar_despesas():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM despesas_operacionais ORDER BY data DESC, id DESC").fetchall()
        return [dict(r) for r in rows]


@app.post("/api/despesas")
def criar_despesa(body: DespesaCreate):
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO despesas_operacionais (data, categoria, descricao, valor_centavos) VALUES (?, ?, ?, ?)",
            (body.data, body.categoria, body.descricao, body.valor_centavos),
        )
        return {"id": cur.lastrowid}


@app.delete("/api/despesas/{despesa_id}")
def excluir_despesa(despesa_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM despesas_operacionais WHERE id = ?", (despesa_id,))
    return {"ok": True}


# ---------------- Dashboard Financeiro (CNPJ + ROI) ----------------

@app.get("/api/dashboard")
def dashboard(mes: str = Query("")):
    filtro_data = f"{mes}%" if mes else "%"
    with get_conn() as conn:
        v = conn.execute(
            """
            SELECT
                COUNT(*) AS qtd_vendas,
                COALESCE(SUM(subtotal_cartas_centavos - desconto_centavos), 0) AS bruto_total,
                COALESCE(SUM(CASE WHEN canal = 'MYP' THEN subtotal_cartas_centavos - desconto_centavos ELSE 0 END), 0) AS bruto_myp,
                COALESCE(SUM(CASE WHEN canal = 'PRESENCIAL' THEN subtotal_cartas_centavos - desconto_centavos ELSE 0 END), 0) AS bruto_presencial,
                COALESCE(SUM(taxa_myp_centavos), 0) AS total_taxas,
                COALESCE(SUM(frete_recebido_centavos - frete_custo_real_centavos - custo_embalagem_centavos), 0) AS saldo_fretes,
                COALESCE(SUM(liquido_centavos), 0) AS liquido_vendas,
                COALESCE(SUM(CASE WHEN status_pagamento = 'PENDENTE' THEN liquido_centavos ELSE 0 END), 0) AS a_receber,
                COALESCE(SUM(CASE WHEN status_pagamento = 'PENDENTE' THEN 1 ELSE 0 END), 0) AS qtd_pendentes
            FROM vendas
            WHERE data LIKE ?
            """,
            (filtro_data,),
        ).fetchone()

        total_compras = conn.execute(
            "SELECT COALESCE(SUM(valor_total_centavos), 0) FROM compras_lotes WHERE data LIKE ?",
            (filtro_data,),
        ).fetchone()[0]

        total_despesas = conn.execute(
            "SELECT COALESCE(SUM(valor_centavos), 0) FROM despesas_operacionais WHERE data LIKE ?",
            (filtro_data,),
        ).fetchone()[0]

        est = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN e.quantidade > 0 THEN e.quantidade ELSE 0 END), 0) AS unidades,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND (e.preco_venda_centavos IS NULL OR e.preco_venda_centavos <= 0) THEN 1 ELSE 0 END), 0) AS sem_preco,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND e.preco_venda_centavos > 0 THEN e.quantidade * e.preco_venda_centavos ELSE 0 END), 0) AS valor_seu_preco,
                COALESCE(SUM(CASE WHEN e.quantidade > 0 AND cat.min_preco_centavos > 0 THEN e.quantidade * cat.min_preco_centavos ELSE 0 END), 0) AS valor_min_myp
            FROM estoque_itens e
            JOIN catalogo_cartas cat ON cat.id = e.catalogo_id
            """
        ).fetchone()

        roi_colecoes = conn.execute(
            """
            SELECT
                c.id,
                c.nome_exibicao,
                COALESCE((SELECT SUM(cp.valor_total_centavos) FROM compras_lotes cp WHERE cp.colecao_id = c.id), 0) AS investido,
                COALESCE((
                    SELECT SUM(vi.quantidade * vi.preco_unitario_centavos)
                    FROM venda_itens vi
                    JOIN estoque_itens e2 ON e2.id = vi.estoque_item_id
                    JOIN catalogo_cartas cat2 ON cat2.id = e2.catalogo_id
                    WHERE cat2.colecao_id = c.id
                ), 0) AS vendido_bruto,
                COALESCE((
                    SELECT SUM(CASE WHEN e3.quantidade > 0 THEN e3.quantidade ELSE 0 END)
                    FROM estoque_itens e3
                    JOIN catalogo_cartas cat3 ON cat3.id = e3.catalogo_id
                    WHERE cat3.colecao_id = c.id
                ), 0) AS unidades_restantes,
                COALESCE((
                    SELECT SUM(CASE WHEN e4.quantidade > 0 AND e4.preco_venda_centavos > 0 THEN e4.quantidade * e4.preco_venda_centavos ELSE 0 END)
                    FROM estoque_itens e4
                    JOIN catalogo_cartas cat4 ON cat4.id = e4.catalogo_id
                    WHERE cat4.colecao_id = c.id
                ), 0) AS valor_restante
            FROM colecoes c
            ORDER BY investido DESC, c.nome_exibicao ASC
            """
        ).fetchall()

        fluxo_caixa = v["liquido_vendas"] - total_compras - total_despesas
        return {
            "vendas": dict(v),
            "total_compras": total_compras,
            "total_despesas": total_despesas,
            "fluxo_caixa": fluxo_caixa,
            "estoque": dict(est),
            "roi_colecoes": [dict(r) for r in roi_colecoes],
        }