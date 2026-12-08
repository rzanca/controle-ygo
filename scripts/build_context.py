"""
Gera docs/SYMBOLS.md e os bundles otimizados para NotebookLM em notebooklm_bundle/.
Usa Python AST e um SQLite temporário — nunca lê nem altera estoque_ygo.db.
"""
from __future__ import annotations

import ast
import gc
import re
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
BUNDLE_DIR = ROOT / "notebooklm_bundle"
IGNORE_DIRS = {".venv", "__pycache__", ".git", ".pytest_cache", "notebooklm_bundle", "backups"}


def listar_arquivos(exts: tuple[str, ...]) -> list[Path]:
    achados = []
    for p in sorted(ROOT.rglob("*")):
        if any(part in IGNORE_DIRS for part in p.parts):
            continue
        if p.is_file() and p.suffix.lower() in exts:
            achados.append(p)
    return achados


def extrair_schema_sqlite() -> list[str]:
    sys.path.insert(0, str(ROOT))
    import database  # noqa: E402

    orig_path = database.DB_PATH
    orig_get_conn = database.get_conn
    abertas: list[sqlite3.Connection] = []

    def get_conn_rastreada() -> sqlite3.Connection:
        c = orig_get_conn()
        abertas.append(c)
        return c

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp_db = Path(tmp) / "schema_probe.db"
        database.DB_PATH = tmp_db
        database.get_conn = get_conn_rastreada
        conn = None
        try:
            database.init_db()
            for c in abertas:
                c.close()
            abertas.clear()

            conn = sqlite3.connect(tmp_db)
            tables = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            linhas = []
            for (tname,) in tables:
                cols = conn.execute(f"PRAGMA table_info({tname})").fetchall()
                col_str = ", ".join(f"{c[1]}:{c[2]}" for c in cols)
                linhas.append(f"- **`{tname}`**: {col_str}")
            return linhas
        finally:
            if conn is not None:
                conn.close()
            for c in abertas:
                try:
                    c.close()
                except Exception:
                    pass
            database.get_conn = orig_get_conn
            database.DB_PATH = orig_path
            gc.collect()


def extrair_simbolos_python(path: Path) -> dict:
    rel = path.relative_to(ROOT).as_posix()
    src = path.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(src, filename=rel)
    linhas_total = len(src.splitlines())

    rotas = []
    classes = []
    funcoes = []

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            bases = [ast.unparse(b) for b in node.bases]
            campos = [
                a.target.id
                for a in node.body
                if isinstance(a, ast.AnnAssign) and isinstance(a.target, ast.Name)
            ]
            classes.append(f"`{node.name}` ({', '.join(bases)}) L{node.lineno}: {', '.join(campos[:12])}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            rota_info = None
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                    metodo = dec.func.attr.upper()
                    if metodo in {"GET", "POST", "PUT", "PATCH", "DELETE"} and dec.args:
                        if isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str):
                            rota_info = f"`{metodo} {dec.args[0].value}` -> `{node.name}()` (L{node.lineno})"
            if rota_info:
                rotas.append(rota_info)
            else:
                args = [a.arg for a in node.args.args]
                funcoes.append(f"`{node.name}({', '.join(args)})` (L{node.lineno})")

    return {"rel": rel, "linhas": linhas_total, "rotas": rotas, "classes": classes, "funcoes": funcoes}


def extrair_simbolos_js(path: Path) -> dict:
    rel = path.relative_to(ROOT).as_posix()
    src = path.read_text(encoding="utf-8", errors="replace")
    linhas = src.splitlines()
    funcs = []
    versao = ""
    for idx, line in enumerate(linhas, 1):
        m_ver = re.search(r"@version\s+([^\s]+)", line)
        if m_ver:
            versao = m_ver.group(1)
        m_fn = re.match(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z0-9_$]+)\s*\(([^)]*)\)", line)
        if m_fn:
            funcs.append(f"`{m_fn.group(1)}({m_fn.group(2).strip()})` (L{idx})")
    return {"rel": rel, "linhas": len(linhas), "versao": versao, "funcoes": funcs}


def gerar_symbols_md() -> str:
    agora = datetime.now().strftime("%Y-%m-%d %H:%M")
    out = ["# SYMBOLS — Controle YGO + MYP", f"_Gerado automaticamente em {agora} por `scripts/build_context.py`._", ""]

    out.append("## Schema SQLite (tabelas reais)")
    out.extend(extrair_schema_sqlite())
    out.append("")

    py_files = [
        p for p in listar_arquivos((".py",))
        if not p.relative_to(ROOT).as_posix().startswith(("tests/", "scripts/", "bootstrap_infra.py"))
    ]
    py_infos = [extrair_simbolos_python(p) for p in py_files]

    out.append("## Rotas FastAPI")
    for info in py_infos:
        if info["rotas"]:
            out.append(f"### `{info['rel']}` ({info['linhas']} linhas)")
            for r in info["rotas"]:
                out.append(f"- {r}")
    out.append("")

    out.append("## Modelos / Classes Python")
    for info in py_infos:
        if info["classes"]:
            out.append(f"### `{info['rel']}`")
            for c in info["classes"]:
                out.append(f"- {c}")
    out.append("")

    out.append("## Funções Auxiliares Python")
    for info in py_infos:
        if info["funcoes"]:
            out.append(f"### `{info['rel']}` ({info['linhas']} linhas)")
            out.append("- " + ", ".join(info["funcoes"]))
    out.append("")

    js_files = listar_arquivos((".js",))
    if js_files:
        out.append("## JavaScript & Userscripts")
        for p in js_files:
            info = extrair_simbolos_js(p)
            v_tag = f" v{info['versao']}" if info["versao"] else ""
            out.append(f"### `{info['rel']}`{v_tag} ({info['linhas']} linhas)")
            if info["funcoes"]:
                out.append("- " + ", ".join(info["funcoes"]))
        out.append("")

    return "\n".join(out).strip() + "\n"


def gerar_bundles(symbols_txt: str) -> None:
    BUNDLE_DIR.mkdir(exist_ok=True)

    partes_arq = [
        ("GEMINI.md", ROOT / "GEMINI.md"),
        ("docs/HANDOFF.md", DOCS_DIR / "HANDOFF.md"),
        ("docs/BACKLOG.md", DOCS_DIR / "BACKLOG.md"),
        ("docs/CONTRATOS_CSV.md", DOCS_DIR / "CONTRATOS_CSV.md"),
    ]
    b1 = ["# BUNDLE 01 — ARQUITETURA, CONTRATOS E MAPA DE SÍMBOLOS\n"]
    for titulo, path in partes_arq:
        if path.exists():
            b1.append(f"\n---\n## ARQUIVO: `{titulo}`\n\n" + path.read_text(encoding="utf-8").strip() + "\n")
    b1.append("\n---\n## ARQUIVO: `docs/SYMBOLS.md`\n\n" + symbols_txt)
    (BUNDLE_DIR / "01_ARQUITETURA_E_CONTRATOS.md").write_text("\n".join(b1), encoding="utf-8")

    code_files = listar_arquivos((".py", ".js", ".html", ".css"))
    b2 = ["# BUNDLE 02 — CÓDIGO-FONTE COMPLETO\n"]
    for p in code_files:
        rel = p.relative_to(ROOT).as_posix()
        if rel in {"scripts/build_context.py", "bootstrap_infra.py"}:
            continue
        lang = {".py": "python", ".js": "javascript", ".html": "html", ".css": "css"}.get(p.suffix.lower(), "")
        conteudo = p.read_text(encoding="utf-8", errors="replace").strip()
        b2.append(f"\n---\n## ARQUIVO: `{rel}`\n\n```{lang}\n{conteudo}\n```\n")
    (BUNDLE_DIR / "02_CODIGO_FONTE.md").write_text("\n".join(b2), encoding="utf-8")


def main() -> None:
    DOCS_DIR.mkdir(exist_ok=True)
    symbols_txt = gerar_symbols_md()
    (DOCS_DIR / "SYMBOLS.md").write_text(symbols_txt, encoding="utf-8")
    gerar_bundles(symbols_txt)
    print("OK: docs/SYMBOLS.md e notebooklm_bundle/ atualizados com sucesso.")


if __name__ == "__main__":
    main()