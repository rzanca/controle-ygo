import sqlite3

import database
from services import backup


def test_garantir_backup_diario_db_inexistente(tmp_path):
    db_inexistente = tmp_path / "nao_existe.db"
    res = backup.garantir_backup_diario(db_path=db_inexistente)
    assert res == {"criado": False, "motivo": "db_inexistente"}


def test_backup_diario_idempotente_e_integro(tmp_path, monkeypatch):
    test_db = tmp_path / "estoque_teste.db"
    monkeypatch.setattr(database, "DB_PATH", test_db)
    database.init_db()

    res1 = backup.garantir_backup_diario(db_path=test_db)
    assert res1["criado"] is True

    backups_dir = backup.obter_dir_backups(test_db)
    arquivos = list(backups_dir.glob("auto_estoque_ygo_*.db"))
    assert len(arquivos) == 1

    # Chamar novamente no mesmo dia não deve duplicar nem sobrescrever
    res2 = backup.garantir_backup_diario(db_path=test_db)
    assert res2["criado"] is False
    assert res2["arquivo"] == res1["arquivo"]
    assert len(list(backups_dir.glob("auto_estoque_ygo_*.db"))) == 1

    # Verificar integridade do SQLite copiado
    conn = sqlite3.connect(arquivos[0])
    try:
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='colecoes'"
        ).fetchone()
        assert row is not None
    finally:
        conn.close()


def test_rotacao_mantem_14_e_preserva_manual(tmp_path, monkeypatch):
    test_db = tmp_path / "estoque_rotacao.db"
    monkeypatch.setattr(database, "DB_PATH", test_db)
    database.init_db()

    backups_dir = backup.obter_dir_backups(test_db)
    backups_dir.mkdir(parents=True, exist_ok=True)

    # 17 snapshots automáticos antigos (datas anteriores a hoje)
    for dia in range(1, 18):
        (backups_dir / f"auto_estoque_ygo_2025-01-{dia:02d}.db").write_bytes(b"dummy")

    manual_pre = backups_dir / "estoque_ygo_pre_infra_20261207.db"
    manual_pre.write_bytes(b"manual-pre-infra")

    res = backup.garantir_backup_diario(manter=14, db_path=test_db)
    assert res["criado"] is True

    restantes = sorted(p.name for p in backups_dir.glob("auto_estoque_ygo_*.db"))
    assert len(restantes) == 14
    # Os 4 mais antigos (01..04) devem ter sido removidos; 05..17 + hoje permanecem
    for dia in range(1, 5):
        assert f"auto_estoque_ygo_2025-01-{dia:02d}.db" not in restantes
    for dia in range(5, 18):
        assert f"auto_estoque_ygo_2025-01-{dia:02d}.db" in restantes
    assert res["arquivo"] in restantes

    # Backup manual pré-infra deve permanecer intacto
    assert manual_pre.exists()
    assert manual_pre.read_bytes() == b"manual-pre-infra"


def test_rotas_backups_e_backup_agora(client):
    # Startup do TestClient já deve ter garantido o snapshot diário em tmp_path
    r_list = client.get("/api/backups")
    assert r_list.status_code == 200
    lista = r_list.json()
    assert any(item["tipo"] == "AUTO" and item["nome"].startswith("auto_estoque_ygo_") for item in lista)

    r_agora = client.post("/api/backups/agora")
    assert r_agora.status_code == 200
    criado = r_agora.json()
    assert criado["tipo"] == "MANUAL"
    assert criado["nome"].startswith("manual_estoque_ygo_")
    assert criado["tamanho_bytes"] > 0

    r_list2 = client.get("/api/backups")
    assert r_list2.status_code == 200
    nomes = [item["nome"] for item in r_list2.json()]
    assert criado["nome"] in nomes
