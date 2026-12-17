"""
Verificação determinística do projeto Controle YGO + MYP (Python 3.12 stdlib pura).
Substitui a lógica em PowerShell para evitar travamentos de I/O e perfil OneDrive.
"""
from __future__ import annotations

import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IGNORE_DIRS = {".venv", "__pycache__", ".git", ".pytest_cache", "backups", "notebooklm_bundle"}

INLINE_HANDLER_RE = re.compile(
    r"""\bon(?:click|change|input|keydown)\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.IGNORECASE,
)
CALL_RE = re.compile(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\(")
WINDOW_ASSIGN_RE = re.compile(r"\bwindow\.([A-Za-z_$][A-Za-z0-9_$]*)\s*=")
WINDOW_ASSIGN_BLOCK_RE = re.compile(r"Object\.assign\s*\(\s*window\s*,\s*\{([^}]*)\}", re.DOTALL)

JS_BUILTINS = {
    "if", "else", "for", "while", "switch", "return", "typeof", "new",
    "this", "event", "window", "document", "console", "alert", "confirm",
    "parseInt", "parseFloat", "Number", "String", "Boolean", "Array",
    "Object", "JSON", "Math", "encodeURIComponent", "decodeURIComponent",
    "stopPropagation", "preventDefault", "closest", "focus", "blur",
    "click", "select", "reset", "submit", "remove", "querySelector",
    "querySelectorAll", "setTimeout", "clearTimeout", "print",
}


def _iter_files(base: Path, suffix: str) -> list[Path]:
    if not base.exists():
        return []
    result: list[Path] = []
    for p in sorted(base.rglob(f"*{suffix}")):
        if any(part in IGNORE_DIRS for part in p.parts):
            continue
        if p.is_file():
            result.append(p)
    return result


def step_1_python_syntax() -> None:
    print("[1/5] Verificando sintaxe Python...")
    py_files = _iter_files(ROOT, ".py")
    for path in py_files:
        try:
            py_compile.compile(str(path), doraise=True)
        except py_compile.PyCompileError as exc:
            print(f"ERRO de sintaxe em {path.relative_to(ROOT)}: {exc}", file=sys.stderr)
            sys.exit(1)


def step_2_js_syntax() -> None:
    print("[2/5] Verificando sintaxe JS (se Node estiver instalado)...")
    node_bin = shutil.which("node")
    if not node_bin:
        print("   Node nao encontrado - pulando check JS.")
        return

    js_files = _iter_files(ROOT / "static" / "js", ".js") + _iter_files(ROOT / "userscripts", ".js")
    for path in js_files:
        res = subprocess.run(
            [node_bin, "--check", str(path)],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            timeout=60,
        )
        if res.returncode != 0:
            sys.exit(res.returncode)


def _extract_window_exports(main_js_text: str) -> set[str]:
    exports = set(WINDOW_ASSIGN_RE.findall(main_js_text))
    for block in WINDOW_ASSIGN_BLOCK_RE.findall(main_js_text):
        for key in re.findall(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\s*(?:[:,}])", block):
            exports.add(key)
    return exports


def _auditar_ids_html(index_html: Path) -> None:
    if not index_html.exists():
        return
    src = index_html.read_text(encoding="utf-8", errors="replace")
    vistos: set[str] = set()
    duplicados: list[str] = []
    for m in re.finditer(r"""\bid\s*=\s*(?:"([^"]+)"|'([^']+)')""", src):
        elem_id = m.group(1) if m.group(1) is not None else (m.group(2) or "")
        if elem_id in vistos and elem_id not in duplicados:
            duplicados.append(elem_id)
        vistos.add(elem_id)
    if duplicados:
        print("ERRO: atributos id duplicados encontrados em static/index.html:", file=sys.stderr)
        for d in duplicados:
            print(f"   - id=\"{d}\"", file=sys.stderr)
        sys.exit(1)


def _limpar_comentarios_strings_js(src: str) -> str:
    # Remove comentários de linha/bloco simples para evitar falsos positivos em regex de import/export
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    src = re.sub(r"(^|[^\w:'\"\\])//[^\n]*", r"\1", src)
    return src


def _auditar_es_modules(js_dir: Path) -> None:
    js_files = _iter_files(js_dir, ".js")
    exports_map: dict[Path, set[str]] = {}
    reexport_stars: list[tuple[Path, Path]] = []
    reexport_named: list[tuple[Path, Path, list[tuple[str, str]]]] = []

    for path in js_files:
        src = _limpar_comentarios_strings_js(path.read_text(encoding="utf-8", errors="replace"))
        exps: set[str] = set()
        exps.update(re.findall(r"\bexport\s+(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)", src))
        exps.update(re.findall(r"\bexport\s+(?:const|let|var|class)\s+([A-Za-z_$][A-Za-z0-9_$]*)", src))
        for m in re.finditer(r"\bexport\s*\{([^}]*)\}(?:\s*from\s*['\"](\./[^'\"]+\.js)['\"])?", src):
            bloco = m.group(1)
            alvo_rel = m.group(2)
            pares: list[tuple[str, str]] = []
            for item in bloco.split(","):
                item = item.strip()
                if not item:
                    continue
                if " as " in item:
                    orig, alias = [p.strip() for p in item.split(" as ", 1)]
                else:
                    orig = alias = item
                exps.add(alias)
                pares.append((orig, alias))
            if alvo_rel:
                alvo = (path.parent / alvo_rel).resolve()
                reexport_named.append((path, alvo, pares))
        for m in re.finditer(r"\bexport\s*\*\s*from\s*['\"](\./[^'\"]+\.js)['\"]", src):
            alvo = (path.parent / m.group(1)).resolve()
            reexport_stars.append((path, alvo))
        exports_map[path.resolve()] = exps

    for _ in range(len(js_files) + 1):
        mudou = False
        for origem, alvo in reexport_stars:
            if alvo in exports_map:
                antes = len(exports_map[origem.resolve()])
                exports_map[origem.resolve()].update(exports_map[alvo])
                if len(exports_map[origem.resolve()]) > antes:
                    mudou = True
        if not mudou:
            break

    erros: list[str] = []
    for origem, alvo, pares in reexport_named:
        rel = origem.relative_to(ROOT).as_posix()
        if alvo not in exports_map:
            erros.append(f"{rel}: re-export de arquivo inexistente `{alvo.name}`")
            continue
        for orig, _alias in pares:
            if orig not in exports_map[alvo]:
                erros.append(f"{rel}: símbolo re-exportado `{orig}` não existe em `{alvo.name}`")

    for path in js_files:
        src = _limpar_comentarios_strings_js(path.read_text(encoding="utf-8", errors="replace"))
        rel = path.relative_to(ROOT).as_posix()
        locais_importados: set[str] = set()
        for m in re.finditer(r"\bimport\s*\{([^}]*)\}\s*from\s*['\"](\./[^'\"]+\.js)['\"]", src):
            bloco = m.group(1)
            alvo_rel = m.group(2)
            alvo = (path.parent / alvo_rel).resolve()
            if alvo not in exports_map:
                erros.append(f"{rel}: import de arquivo inexistente `{alvo_rel}`")
                continue
            for item in bloco.split(","):
                item = item.strip()
                if not item:
                    continue
                if " as " in item:
                    orig, local = [p.strip() for p in item.split(" as ", 1)]
                else:
                    orig = local = item
                if local in locais_importados:
                    erros.append(f"{rel}: redeclaração de import `{local}`")
                locais_importados.add(local)
                if orig not in exports_map[alvo]:
                    erros.append(f"{rel}: `{orig}` importado de `{alvo_rel}` não é exportado por ele")

    if erros:
        print("ERRO na auditoria de ES Modules (static/js):", file=sys.stderr)
        for e in erros:
            print(f"   - {e}", file=sys.stderr)
        sys.exit(1)


def step_3_inline_handlers() -> None:
    print("[3/5] Auditando handlers inline (window em static/js/main.js), ES Modules e IDs HTML...")
    _auditar_ids_html(ROOT / "static" / "index.html")
    _auditar_es_modules(ROOT / "static" / "js")
    main_js = ROOT / "static" / "js" / "main.js"
    if not main_js.exists():
        print("ERRO: static/js/main.js nao encontrado.", file=sys.stderr)
        sys.exit(1)

    exports = _extract_window_exports(main_js.read_text(encoding="utf-8", errors="replace"))

    estoque_grid_js = ROOT / "static" / "js" / "estoque_grid.js"
    if estoque_grid_js.exists():
        grid_src = estoque_grid_js.read_text(encoding="utf-8", errors="replace")
        for tr_match in re.finditer(r"<tr\b[\s\S]*?</tr>", grid_src, re.IGNORECASE):
            if INLINE_HANDLER_RE.search(tr_match.group(0)):
                print(
                    "ERRO: static/js/estoque_grid.js nao deve conter handlers inline em <tr>.",
                    file=sys.stderr,
                )
                sys.exit(1)

    targets: list[Path] = []
    index_html = ROOT / "static" / "index.html"
    if index_html.exists():
        targets.append(index_html)
    targets.extend(_iter_files(ROOT / "static" / "js", ".js"))

    missing: list[str] = []
    for path in targets:
        src = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix == ".js":
            src = re.sub(r"\$\{[^}]*\}", "TEMPLATE_VAL", src)
        rel = path.relative_to(ROOT).as_posix()
        for match in INLINE_HANDLER_RE.finditer(src):
            expr = match.group(1) if match.group(1) is not None else (match.group(2) or "")
            for fn_match in CALL_RE.finditer(expr):
                fn_name = fn_match.group(1)
                prefix = expr[: fn_match.start()]
                # Ignora chamadas em propriedades (ex.: event.stopPropagation(), this.closest())
                if prefix.rstrip().endswith(".") and not prefix.rstrip().endswith("window."):
                    continue
                if fn_name in JS_BUILTINS:
                    continue
                if fn_name not in exports:
                    missing.append(f"{rel}: {fn_name}() em `{expr.strip()}`")

    if missing:
        print("ERRO: funcoes chamadas em handlers inline nao registradas em window (main.js):", file=sys.stderr)
        for item in missing:
            print(f"   - {item}", file=sys.stderr)
        sys.exit(1)


def step_4_pytest() -> None:
    print("[4/5] Rodando suite de testes (pytest)...")
    res = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        timeout=120,
    )
    if res.returncode != 0:
        sys.exit(res.returncode)


def step_5_build_context() -> None:
    print("[5/5] Atualizando docs/SYMBOLS.md e notebooklm_bundle/...")
    res = subprocess.run(
        [sys.executable, "scripts/build_context.py"],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        timeout=120,
    )
    if res.returncode != 0:
        sys.exit(res.returncode)


def main() -> None:
    step_1_python_syntax()
    step_2_js_syntax()
    step_3_inline_handlers()
    step_4_pytest()
    step_5_build_context()
    print("TUDO OK! Pronto para commit ou upload no NotebookLM.")
    sys.stdout.flush()
    sys.stderr.flush()
    sys.exit(0)


if __name__ == "__main__":
    main()
