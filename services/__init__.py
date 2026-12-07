from datetime import datetime


def agora_iso() -> str:
    """Retorna timestamp local formatado para persistência no SQLite."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
