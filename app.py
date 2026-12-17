from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import database
from routers import clientes, colecoes, envios, estoque, estoque_lote, financeiro, importacao, reservas, vendas
from services import backup


@asynccontextmanager
async def lifespan(_app: FastAPI):
    database.init_db()
    try:
        backup.garantir_backup_diario()
    except Exception as exc:
        print(f"[backup] Falha ao executar backup diário automático: {exc}")
    yield


app = FastAPI(title="Controle YGO + MYP", lifespan=lifespan)
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/backup")
def baixar_backup():
    if not database.DB_PATH.exists():
        raise HTTPException(404, "Banco de dados ainda não existe.")
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    return FileResponse(
        database.DB_PATH,
        filename=f"backup_estoque_ygo_{stamp}.db",
        media_type="application/octet-stream",
    )


@app.get("/api/backups")
def listar_backups():
    return backup.listar_backups()


@app.post("/api/backups/agora")
def criar_backup_agora():
    try:
        return backup.criar_backup_manual()
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc))


for _router in (colecoes.router, importacao.router, estoque.router, estoque_lote.router, clientes.router, vendas.router, financeiro.router, reservas.router, envios.router):
    app.include_router(_router)
