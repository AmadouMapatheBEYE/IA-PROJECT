"""
Point d'entrée FastAPI.
Lance avec : uvicorn app.main:app --reload
"""
import logging
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)

WORK_DIR = Path(os.getenv("WORK_DIR", "./work")).resolve()
WORK_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="AgentFlow API",
    description="Plateforme visuelle de création d'agents IA — ISI M2GL 2026-2027",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"statut": "ok", "work_dir": str(WORK_DIR)}
