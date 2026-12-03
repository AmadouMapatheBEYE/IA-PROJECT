"""
Schémas Pydantic du format JSON Workflow.
Un workflow est un graphe de blocs reliés par des arêtes.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class TypeBloc(str, Enum):
    entree = "entree"
    agent = "agent"
    outil = "outil"
    sortie = "sortie"


class ConfigAgent(BaseModel):
    fournisseur: str = Field(default="openai", description="openai | google | ollama")
    modele: str = Field(default="gpt-4o-mini")
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    systeme: str = Field(default="Tu es un assistant utile.")
    max_iterations: int = Field(default=10, ge=1, le=50)


class ConfigOutil(BaseModel):
    type_outil: Literal["excel_tool", "fs_tool"]
    racine: str = Field(description="Chemin relatif (depuis le dossier de travail) ou absolu du dossier racine")
    human_in_the_loop: bool = Field(default=True)
    suppression_activee: bool = Field(default=False)


class ConfigEntree(BaseModel):
    message_accueil: str = Field(default="Bonjour, comment puis-je vous aider ?")


class ConfigSortie(BaseModel):
    format: Literal["texte", "markdown"] = Field(default="markdown")


class Bloc(BaseModel):
    id: str
    type: TypeBloc
    label: str = Field(default="")
    config: dict[str, Any] = Field(default_factory=dict)
    # Position sur le canvas (ignorée par le compilateur, utilisée par le frontend)
    position: dict[str, float] = Field(default_factory=lambda: {"x": 0.0, "y": 0.0})


class Arete(BaseModel):
    id: str
    source: str = Field(description="id du bloc source")
    target: str = Field(description="id du bloc cible")
    source_handle: Optional[str] = Field(default=None)
    target_handle: Optional[str] = Field(default=None)


class Workflow(BaseModel):
    id: str
    nom: str = Field(default="Workflow sans nom")
    blocs: list[Bloc] = Field(default_factory=list)
    aretes: list[Arete] = Field(default_factory=list)

    def bloc_par_id(self, bid: str) -> Bloc:
        for b in self.blocs:
            if b.id == bid:
                return b
        raise KeyError(f"Bloc '{bid}' introuvable")

    def successeurs(self, bid: str) -> list[Bloc]:
        ids = {a.target for a in self.aretes if a.source == bid}
        return [self.bloc_par_id(i) for i in ids]

    def predecesseurs(self, bid: str) -> list[Bloc]:
        ids = {a.source for a in self.aretes if a.target == bid}
        return [self.bloc_par_id(i) for i in ids]
