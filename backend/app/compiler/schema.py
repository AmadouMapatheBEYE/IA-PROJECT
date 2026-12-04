"""
Format JSON d'un workflow (le contrat du sujet) : les `nodes` et `edges` de React Flow.
Un modèle Pydantic par type de bloc.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

TypeBloc = Literal["input", "agent", "excel_tool", "fs_tool", "output"]
TYPES_OUTILS = ("excel_tool", "fs_tool")


class DonneesBloc(BaseModel):
    # Une clé mal orthographiée (« human_reveiw ») doit être signalée, pas ignorée.
    model_config = ConfigDict(extra="forbid")
    label: str = ""


class InputData(DonneesBloc):
    welcome_message: str = "Bonjour, comment puis-je vous aider ?"


class AgentData(DonneesBloc):
    provider: Literal["ollama", "google", "openai", "groq"] = "ollama"
    model: str = Field(min_length=1)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    system_prompt: str = "Tu es un assistant utile."
    max_iterations: int = Field(default=10, ge=1, le=50)
    memory: bool = True

    @model_validator(mode="before")
    @classmethod
    def deduire_fournisseur(cls, valeurs: Any) -> Any:
        if isinstance(valeurs, dict) and not valeurs.get("provider"):
            modele = str(valeurs.get("model", ""))
            for prefixe, fournisseur in (("gpt-", "openai"), ("gemini", "google")):
                if modele.startswith(prefixe):
                    return {**valeurs, "provider": fournisseur}
        return valeurs


class ExcelData(DonneesBloc):
    root: str = Field(min_length=1)
    allow_read: bool = True
    allow_write: bool = False
    allow_calculations: bool = False  # calculs de notes en Python (exige l'écriture)
    human_review: bool = True


class FsData(DonneesBloc):
    root: str = Field(min_length=1)
    extensions: list[str] = Field(default_factory=lambda: [".xlsx", ".csv", ".txt"])
    allow_write: bool = False
    allow_delete: bool = False
    human_review: bool = True


class OutputData(DonneesBloc):
    format: Literal["text", "markdown"] = "markdown"


MODELES: dict[str, type[DonneesBloc]] = {
    "input": InputData,
    "agent": AgentData,
    "excel_tool": ExcelData,
    "fs_tool": FsData,
    "output": OutputData,
}


class Noeud(BaseModel):
    id: str
    type: TypeBloc
    position: dict[str, float] = Field(default_factory=lambda: {"x": 0.0, "y": 0.0})
    data: dict[str, Any] = Field(default_factory=dict)

    def config(self) -> Any:
        return MODELES[self.type].model_validate(self.data)


class Arete(BaseModel):
    id: Optional[str] = None
    source: str
    target: str
    sourceHandle: Optional[str] = None
    targetHandle: Optional[str] = None


class Workflow(BaseModel):
    id: str = ""
    name: str = "Workflow sans nom"
    nodes: list[Noeud] = Field(default_factory=list)
    edges: list[Arete] = Field(default_factory=list)

    def noeuds_de_type(self, *types: str) -> list[Noeud]:
        return [n for n in self.nodes if n.type in types]

    def noeud_unique(self, type_bloc: str) -> Noeud:
        trouves = self.noeuds_de_type(type_bloc)
        if len(trouves) != 1:
            raise ValueError(f"Le workflow doit contenir exactement un bloc {type_bloc}")
        return trouves[0]

    def relies_a(self, noeud_id: str, poignee: str) -> list[Noeud]:
        sources = {e.source for e in self.edges if e.target == noeud_id and e.targetHandle == poignee}
        return [n for n in self.nodes if n.id in sources]
