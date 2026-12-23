"""Point d'entree de l'API."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .database import init_db
from .routers import admin, agent, read
from .security import RateLimiter

MAX_BODY = 64 * 1024
limiter = RateLimiter()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Supervision", lifespan=lifespan)


@app.middleware("http")
async def protect(request: Request, call_next):
    client = request.client.host if request.client else "?"
    if not limiter.allow(client):
        return JSONResponse({"detail": "Trop de requetes"}, 429, {"Retry-After": "60"})
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_BODY:
        return JSONResponse({"detail": "Requete trop grande"}, 413)
    return await call_next(request)


# Ajoute en dernier pour que les erreurs 429 et 413 portent aussi les en-tetes CORS
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_list,
                   allow_methods=["GET", "POST", "PATCH", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"])


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(agent.router)
app.include_router(admin.router)
app.include_router(read.router)
