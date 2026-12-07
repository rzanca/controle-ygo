from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import database
from routers import clientes, colecoes, estoque, financeiro, importacao, vendas

app = FastAPI(title="Controle YGO + MYP")
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

database.init_db()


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


for _router in (colecoes.router, importacao.router, estoque.router, clientes.router, vendas.router, financeiro.router):
    app.include_router(_router)
