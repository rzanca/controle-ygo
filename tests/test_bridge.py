from pathlib import Path

import database
from services import backup


def _obter_token(client) -> str:
    r = client.get("/api/bridge/config?revelar=1")
    assert r.status_code == 200
    data = r.json()
    assert data["token_configurado"] is True
    assert data["token"]
    return data["token"]


def _headers(token: str) -> dict:
    return {"X-YGO-Bridge-Token": token}


def test_bridge_token_auth_rotacao_e_desativacao(client):
    # Config mascarada não vaza token completo
    r_mask = client.get("/api/bridge/config")
    assert r_mask.status_code == 200
    assert r_mask.json()["token_configurado"] is True
    assert "token" not in r_mask.json()
    assert "..." in r_mask.json()["token_preview"]

    token = _obter_token(client)

    # Ping exige token válido
    assert client.get("/api/bridge/ping").status_code == 401
    assert client.get("/api/bridge/ping", headers=_headers("token_invalido")).status_code == 401

    r_ping = client.get("/api/bridge/ping", headers=_headers(token))
    assert r_ping.status_code == 200
    assert r_ping.json()["ok"] is True
    assert r_ping.json()["versao_ponte"] == "2.1.0"
    assert r_ping.json()["inbox_pendentes"] == 0

    # Desativar ponte -> 503
    r_off = client.put("/api/bridge/config", json={"ativo": False})
    assert r_off.status_code == 200
    assert r_off.json()["ativo"] is False
    assert client.get("/api/bridge/ping", headers=_headers(token)).status_code == 503

    # Reativar e rotacionar token
    assert client.put("/api/bridge/config", json={"ativo": True}).status_code == 200
    r_rot = client.post("/api/bridge/config/rotacionar-token")
    assert r_rot.status_code == 200
    novo_token = r_rot.json()["token"]
    assert novo_token != token
    assert client.get("/api/bridge/ping", headers=_headers(token)).status_code == 401
    assert client.get("/api/bridge/ping", headers=_headers(novo_token)).status_code == 200


def test_bridge_cors_restrito(client):
    for origin_ok in ("https://mypcards.com", "https://www.mypcards.com", "https://yugipedia.com"):
        r = client.options(
            "/api/bridge/ping",
            headers={
                "Origin": origin_ok,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-YGO-Bridge-Token",
            },
        )
        assert r.status_code == 200
        assert r.headers.get("access-control-allow-origin") == origin_ok

    r_evil = client.options(
        "/api/bridge/ping",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-YGO-Bridge-Token",
        },
    )
    assert "access-control-allow-origin" not in r_evil.headers


def test_bridge_backup_pre_mutacao_e_rotacao(tmp_path, monkeypatch):
    db_file = tmp_path / "estoque_teste.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()

    auto_res = backup.garantir_backup_diario(manter=14, db_path=db_file)
    assert auto_res["criado"] is True
    backups_dir = backup.obter_dir_backups(db_file)
    auto_path = backups_dir / auto_res["arquivo"]
    assert auto_path.exists()

    # Cria 4 backups pre_bridge mantendo apenas 2 -> deve manter auto intacto
    for i in range(4):
        res = backup.criar_backup_pre_mutacao(motivo=f"sync_{i}", manter=2, db_path=db_file)
        assert res["criado"] is True
        assert res["tipo"] == "PRE_BRIDGE"
        assert res["arquivo"].startswith(backup.BRIDGE_PREFIX)

    assert auto_path.exists()
    listagem = backup.listar_backups(db_path=db_file)
    pre_bkps = [b for b in listagem if b["tipo"] == "PRE_BRIDGE"]
    auto_bkps = [b for b in listagem if b["tipo"] == "AUTO"]
    assert len(pre_bkps) == 2
    assert len(auto_bkps) == 1

    # DB inexistente não explode
    res_inex = backup.criar_backup_pre_mutacao(motivo="teste", db_path=tmp_path / "nao_existe.db")
    assert res_inex["criado"] is False
    assert res_inex["motivo"] == "db_inexistente"


def test_bridge_inbox_jobs_e_colecoes(client):
    token = _obter_token(client)
    with database.get_conn() as conn:
        from services import bridge as bridge_svc

        inbox_id = bridge_svc.criar_ou_atualizar_inbox(
            conn,
            tipo="PEDIDO_MYP",
            titulo="Pedido MYP #12345",
            payload={"pedido_id": "12345", "itens": []},
            resumo={"pedido_id": "12345", "total_itens": 0},
            referencia_externa="12345",
            substituir_pendente_mesma_ref=True,
        )
        # Reenvio com mesma ref atualiza o registro pendente existente
        inbox_id2 = bridge_svc.criar_ou_atualizar_inbox(
            conn,
            tipo="PEDIDO_MYP",
            titulo="Pedido MYP #12345 (atualizado)",
            payload={"pedido_id": "12345", "itens": [{"x": 1}]},
            resumo={"pedido_id": "12345", "total_itens": 1},
            referencia_externa="12345",
            substituir_pendente_mesma_ref=True,
        )
        assert inbox_id == inbox_id2

    r_list = client.get("/api/bridge/inbox?status=PENDENTE")
    assert r_list.status_code == 200
    assert r_list.json()["pendentes"]["total"] == 1
    assert "payload" not in r_list.json()["itens"][0]

    r_det = client.get(f"/api/bridge/inbox/{inbox_id}")
    assert r_det.status_code == 200
    assert r_det.json()["payload"]["pedido_id"] == "12345"

    r_patch = client.patch(f"/api/bridge/inbox/{inbox_id}", json={"status": "CONSUMIDO"})
    assert r_patch.status_code == 200
    assert r_patch.json()["status"] == "CONSUMIDO"
    assert client.get("/api/bridge/inbox?status=PENDENTE").json()["pendentes"]["total"] == 0

    # Jobs: criar -> consultar -> pausar -> concluir
    r_job = client.post(
        "/api/bridge/jobs",
        json={"tipo": "ATUALIZAR_COTACOES", "modo": "FETCH_LEITURA", "itens": [{"colecao_id": 1}]},
    )
    assert r_job.status_code == 200
    job_id = r_job.json()["id"]

    # Acesso externo sem token deve falhar com 401
    assert client.get("/api/bridge/jobs/ativo", headers={"Origin": "https://mypcards.com"}).status_code == 401
    r_ativo = client.get("/api/bridge/jobs/ativo", headers=_headers(token))
    assert r_ativo.status_code == 200
    assert r_ativo.json()["job"]["id"] == job_id

    r_upd = client.patch(
        f"/api/bridge/jobs/{job_id}",
        headers=_headers(token),
        json={"status": "CONCLUIDO", "indice_atual": 1, "resultado_append": {"ok": True}},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["status"] == "CONCLUIDO"
    assert len(r_upd.json()["resultados"]) == 1
    assert client.get("/api/bridge/jobs/ativo").json()["job"] is None

    # Coleções via ponte
    r_cols = client.get("/api/bridge/colecoes", headers=_headers(token))
    assert r_cols.status_code == 200
    assert isinstance(r_cols.json()["colecoes"], list)
