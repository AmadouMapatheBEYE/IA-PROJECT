# AgentFlow — ISI M2GL 2026-2027

Plateforme visuelle de création d'agents IA. L'utilisateur dessine un agent sur un canvas ReactFlow, le configure, puis l'exécute. Le backend Python compile le graphe JSON en un agent LangGraph exécutable.

---

## Architecture

```
Projet01_M2GL/
├── backend/
│   ├── app/
│   │   ├── tools/
│   │   │   ├── security.py        # chemin_sur() — défense traversée de répertoire
│   │   │   ├── excel_tool.py      # Tool 01 : openpyxl (lire/écrire classeurs)
│   │   │   └── fs_tool.py         # Tool 02 : système de fichiers
│   │   ├── compiler/
│   │   │   ├── schema.py          # Modèles Pydantic Workflow / Bloc / Arête
│   │   │   ├── validator.py       # Validation sémantique (cycles, champs manquants)
│   │   │   └── compiler.py        # JSON → LangGraph StateGraph
│   │   ├── agent/
│   │   │   └── runner.py          # Cycle de vie run, streaming, human-in-the-loop
│   │   ├── api/
│   │   │   └── routes.py          # FastAPI REST + SSE
│   │   └── main.py
│   ├── tests/                     # pytest — unitaires + intégration
│   ├── scenarios/
│   │   └── notes_m2gl.json        # Scénario démo ISI
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/            # Canvas, Palette, ConfigPanel, ChatPanel, Toolbar
│       ├── store/workflowStore.ts # Zustand
│       ├── api/client.ts          # Axios + SSE
│       └── types/workflow.ts
├── work/                          # Dossier de travail (fichiers Excel, sorties)
├── docker-compose.yml
└── .env.example
```

---

## Démarrage rapide

### Prérequis
- Python 3.11+
- Node.js 20+
- (optionnel) Docker + Docker Compose

### Backend (développement)

```bash
cd backend
python -m venv .venv
# Windows :
.venv\Scripts\activate
# Linux/Mac :
source .venv/bin/activate

pip install -r requirements.txt

# Copier et remplir la clé LLM
cp ../.env.example ../.env

# Copier le fichier de notes dans le dossier de travail
cp ../notes_M2GL.xlsx ../work/

uvicorn app.main:app --reload
# → http://localhost:8000
# → http://localhost:8000/docs  (Swagger)
```

### Frontend (développement)

```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

### Docker Compose (tout en un)

```bash
cp .env.example .env
# Remplir OPENAI_API_KEY dans .env
cp notes_M2GL.xlsx work/

docker compose up --build
# Backend  → http://localhost:8000
# Frontend → http://localhost:5173
```

---

## Tests

```bash
cd backend
pytest -v
```

Les tests couvrent :
- **Sécurité** : traversée de répertoire, chemins absolus
- **ExcelTool** : lister, lire, écrire, créer classeur, ajouter feuille
- **FsTool** : lister, lire, écrire, déplacer, supprimer (activé/désactivé)
- **Validateur** : cycles, blocs manquants, champs absents
- **Compilateur** : création du graphe, exécution avec LLM mocké

---

## API REST

| Méthode | Route | Description |
|---|---|---|
| POST | `/api/v1/workflows` | Créer un workflow |
| GET | `/api/v1/workflows/{id}` | Charger |
| PUT | `/api/v1/workflows/{id}` | Sauvegarder |
| POST | `/api/v1/workflows/{id}/validate` | Valider |
| POST | `/api/v1/workflows/{id}/run` | Lancer une exécution |
| GET | `/api/v1/runs/{run_id}/events` | Stream SSE des événements |
| POST | `/api/v1/runs/{run_id}/decision` | Approuver / Refuser (human-in-the-loop) |
| GET | `/api/v1/workflows/{id}/runs` | Historique |

---

## Scénario de démo — Notes M2GL

1. Copier `notes_M2GL.xlsx` dans `work/`
2. Dans l'interface, cliquer **Scénario démo**
3. Cliquer **▶** ou envoyer le message : *"Calcule les moyennes et génère le rapport"*
4. Observer la trace en direct : chaque appel d'outil s'allume
5. Approuver les écritures quand la validation humaine apparaît
6. Le rapport final est créé dans `work/resultats_M2GL.xlsx`

---

## Règle de calcul

```
note_module  = 0.4 × CC + 0.6 × Examen   (ABS = 0)
moyenne_gen  = Σ(note_module × coeff) / Σ(coeff)

Coefficients :
  Agents IA                  3
  Génie logiciel avancé      3
  Architecture logicielle    2
  Bases de données avancées  2
  Gestion de projet          1
```

---

## Stack technique

| Couche | Technologie |
|---|---|
| LLM | OpenAI GPT-4o-mini / Gemini / Ollama |
| Agent | LangChain + LangGraph (ReAct + human-in-the-loop) |
| Backend | Python 3.11, FastAPI, openpyxl, SQLAlchemy + SQLite |
| Frontend | React 18, ReactFlow (@xyflow/react), Zustand, Tailwind CSS |
| Déploiement | Docker Compose |
