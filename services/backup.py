from datetime import datetime
from pathlib import Path
import sqlite3

import database

AUTO_PREFIX = "auto_estoque_ygo_"
MANUAL_PREFIX = "manual_estoque_ygo_"


def obter_dir_backups(db_path: Path | None = None) -> Path:
    base_db = Path(db_path) if db_path is not None else Path(database.DB_PATH)
    return base_db.parent / "backups"


def executar_backup_sqlite(destino: Path, origem: Path | None = None) -> Path:
    src_path = Path(origem) if origem is not None else Path(database.DB_PATH)
    if not src_path.exists():
        raise FileNotFoundError(f"Banco de dados não encontrado: {src_path}")

    dst_path = Path(destino)
    dst_path.parent.mkdir(parents=True, exist_ok=True)

    src_conn: sqlite3.Connection | None = None
    dst_conn: sqlite3.Connection | None = None
    try:
        src_conn = sqlite3.connect(src_path)
        dst_conn = sqlite3.connect(dst_path)
        src_conn.backup(dst_conn)
    finally:
        if dst_conn is not None:
            dst_conn.close()
        if src_conn is not None:
            src_conn.close()

    return dst_path


def _rotacionar_backups_automaticos(backups_dir: Path, manter: int) -> list[str]:
    if manter < 0:
        return []
    arquivos = sorted(
        (p for p in backups_dir.glob(f"{AUTO_PREFIX}*.db") if p.is_file()),
        key=lambda p: p.name,
        reverse=True,
    )
    removidos: list[str] = []
    for antigo in arquivos[manter:]:
        antigo.unlink(missing_ok=True)
        removidos.append(antigo.name)
    return removidos


def garantir_backup_diario(manter: int = 14, db_path: Path | None = None) -> dict:
    src_path = Path(db_path) if db_path is not None else Path(database.DB_PATH)
    if not src_path.exists():
        return {"criado": False, "motivo": "db_inexistente"}

    backups_dir = obter_dir_backups(src_path)
    backups_dir.mkdir(parents=True, exist_ok=True)

    hoje = datetime.now().strftime("%Y-%m-%d")
    destino = backups_dir / f"{AUTO_PREFIX}{hoje}.db"

    if destino.exists():
        return {"criado": False, "arquivo": destino.name, "caminho": str(destino)}

    executar_backup_sqlite(destino, origem=src_path)
    removidos = _rotacionar_backups_automaticos(backups_dir, manter)
    return {
        "criado": True,
        "arquivo": destino.name,
        "caminho": str(destino),
        "removidos": removidos,
    }


def criar_backup_manual(db_path: Path | None = None) -> dict:
    src_path = Path(db_path) if db_path is not None else Path(database.DB_PATH)
    backups_dir = obter_dir_backups(src_path)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    destino = backups_dir / f"{MANUAL_PREFIX}{stamp}.db"

    executar_backup_sqlite(destino, origem=src_path)
    stat = destino.stat()
    return {
        "nome": destino.name,
        "tipo": "MANUAL",
        "tamanho_bytes": stat.st_size,
        "modificado_em": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
    }


def listar_backups(db_path: Path | None = None) -> list[dict]:
    backups_dir = obter_dir_backups(db_path)
    if not backups_dir.exists():
        return []

    itens: list[tuple[float, str, dict]] = []
    for arq in backups_dir.glob("*.db"):
        if not arq.is_file():
            continue
        stat = arq.stat()
        tipo = "AUTO" if arq.name.startswith(AUTO_PREFIX) else "MANUAL"
        itens.append(
            (
                stat.st_mtime,
                arq.name,
                {
                    "nome": arq.name,
                    "tipo": tipo,
                    "tamanho_bytes": stat.st_size,
                    "modificado_em": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                },
            )
        )

    itens.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [item[2] for item in itens]
