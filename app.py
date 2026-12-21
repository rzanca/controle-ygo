from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import database
from routers import bridge, clientes, colecoes, envios, estoque, estoque_lote, financeiro, importacao, precificacao, reservas, vendas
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
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://mypcards.com",
        "https://www.mypcards.com",
        "https://yugipedia.com",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "X-YGO-Bridge-Token"],
)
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


for _router in (bridge.router, colecoes.router, importacao.router, estoque.router, estoque_lote.router, precificacao.router, clientes.router, vendas.router, financeiro.router, reservas.router, envios.router):
    app.include_router(_router)
