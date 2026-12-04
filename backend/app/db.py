"""Persistance SQLite (SQLAlchemy) : workflows, exécutions, événements, journal des outils."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, ForeignKey, String, Text, create_engine, update
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def maintenant() -> str:
    return datetime.now(timezone.utc).isoformat()


class Base(DeclarativeBase):
    pass


class WorkflowRow(Base):
    __tablename__ = "workflows"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str]
    document: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[str]


class RunRow(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    workflow_id: Mapped[str] = mapped_column(index=True)
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str]  # running | waiting | done | error | cancelled
    snapshot: Mapped[dict] = mapped_column(JSON)  # workflow tel qu'exécuté, pour la reprise
    created_at: Mapped[str]


class EventRow(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    type: Mapped[str]
    data: Mapped[dict] = mapped_column(JSON)
    ts: Mapped[str]


class ToolLogRow(Base):
    __tablename__ = "tool_logs"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    workflow_id: Mapped[str]
    run_id: Mapped[str] = mapped_column(index=True)
    function: Mapped[str]
    args: Mapped[dict] = mapped_column(JSON)
    duration_ms: Mapped[float]
    result: Mapped[str] = mapped_column(Text)
    ts: Mapped[str]


class BaseDeDonnees:
    def __init__(self, chemin):
        self.engine = create_engine(f"sqlite:///{chemin}", connect_args={"check_same_thread": False, "timeout": 30})
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(self.engine, expire_on_commit=False)

    def ajouter(self, ligne):
        with self.session.begin() as s:
            s.add(ligne)
        return ligne

    def changer_statut(self, run_id: str, nouveau: str, attendu: str | None = None) -> bool:
        """Mise à jour atomique ; renvoie False si le statut attendu ne correspond plus."""
        requete = update(RunRow).where(RunRow.id == run_id).values(status=nouveau)
        if attendu:
            requete = requete.where(RunRow.status == attendu)
        with self.session.begin() as s:
            return s.execute(requete).rowcount == 1

    def interrompre_runs_orphelins(self) -> None:
        """Après un redémarrage, une exécution « running » n'a plus de thread."""
        with self.session.begin() as s:
            s.execute(update(RunRow).where(RunRow.status == "running").values(status="error"))
