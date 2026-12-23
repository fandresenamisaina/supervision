"""Point d'entree : l'API existante (main.py) + le moteur d'alertes."""
import asyncio
from contextlib import asynccontextmanager

from .database import SessionLocal, init_db
from .main import app
from .services.alerts import seed_rules
from .services.scheduler import run

original_lifespan = app.router.lifespan_context


@asynccontextmanager
async def lifespan(application):
    async with original_lifespan(application) as state:
        init_db()
        with SessionLocal() as db:
            seed_rules(db)
        task = asyncio.create_task(run())
        try:
            yield state
        finally:
            task.cancel()


app.router.lifespan_context = lifespan
