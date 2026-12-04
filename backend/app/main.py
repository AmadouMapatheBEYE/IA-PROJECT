"""Point d'entrée FastAPI : uvicorn app.main:app --reload"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agent.runner import Moteur
from app.api.routes import router
from app.settings import data_dir, preparer_workspace

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s")


@asynccontextmanager
async def cycle_de_vie(app: FastAPI):
    preparer_workspace()
    app.state.moteur = Moteur(data_dir())
    yield
    app.state.moteur.fermer()


app = FastAPI(title="AgentFlow API", version="1.0.0", lifespan=cycle_de_vie)
# Routes du sujet à la racine, et sous /api/v1 pour le proxy du front.
app.include_router(router)
app.include_router(router, prefix="/api/v1", include_in_schema=False)


@app.get("/health")
def health():
    return {"status": "ok"}
