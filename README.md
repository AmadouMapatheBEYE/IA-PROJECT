# AgentFlow — ISI M2GL 2026-2027

Plateforme visuelle de création d'agents IA : on dessine un agent sur un canevas React Flow, on le
configure, puis on l'exécute en suivant chaque appel d'outil en direct. Le back-end compile le JSON du
workflow en un graphe LangGraph.

## Architecture

```
backend/app/
  tools/       security.py (bac à sable), excel_tool.py (Tool01), fs_tool.py (Tool02)
  compiler/    schema.py (JSON + Pydantic), validator.py, compiler.py (JSON -> StateGraph)
  agent/       runner.py (exécution, interruption et reprise)
  api/         routes.py (REST + SSE)
  db.py        workflows, exécutions, événements, journal des outils (SQLAlchemy + SQLite)
frontend/src/  components/, store/ (Zustand), api/
```

Graphe compilé :

```
START -> modele -+-> validation (interrupt) -> outils (ToolNode) -+-> modele
                 |       ^         '-- refus ----------------------|---^
                 |       '------------- appel suivant -------------'
                 '-> END
```

## Installation

Prérequis : Python 3.11+, Node.js 20+, et [Ollama](https://ollama.com) (local ou en conteneur).

### Modèle

Avec Ollama installé sur le poste :

```powershell
ollama pull qwen2.5:3b
```

Ou avec Docker :

```powershell
docker compose up -d ollama
```

```powershell
docker compose exec ollama ollama pull qwen2.5:3b
```

Aucun fichier `.env` n'est nécessaire avec Ollama. Pour un fournisseur en ligne (Gemini, Groq,
OpenAI), copier `.env.example` en `.env`, renseigner la clé et choisir le fournisseur dans le bloc Agent.

### API

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate          # Linux/Mac : source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload   # http://localhost:8000/docs
```

### Interface

```powershell
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

### Docker Compose (tout en un)

```powershell
docker compose up --build
```

Pour réutiliser un volume de modèles Ollama existant, définir `OLLAMA_VOLUME` dans `.env`.

## Tests

```powershell
cd backend
pytest
```

Sans réseau ni clé : sorties du bac à sable, les deux outils, le validateur, et des tests de bout en
bout avec un modèle simulé (pause, approbation, refus, mémoire, reprise après redémarrage).

Scénario avec un vrai modèle, l'API étant lancée (plusieurs minutes sur CPU) :

```powershell
python tests/e2e_reel.py qwen2.5:3b
```

## Format du workflow

Les `nodes` et `edges` de React Flow ; exemple complet dans `backend/scenarios/notes_m2gl.json`.

| type | champs de `data` |
|---|---|
| `input` | `welcome_message` |
| `agent` | `provider` (ollama, google, groq, openai), `model`, `temperature`, `system_prompt`, `max_iterations`, `memory` |
| `excel_tool` | `root`, `allow_read`, `allow_write`, `allow_calculations`, `human_review` |
| `fs_tool` | `root`, `extensions`, `allow_write`, `allow_delete`, `human_review` |
| `output` | `format` (text, markdown) |

Un outil se branche par une arête `{"source": "excel", "target": "agent", "targetHandle": "tools"}`.

## API

| Méthode | Route | Rôle |
|---|---|---|
| GET, POST | `/workflows` | Lister, créer |
| GET, PUT | `/workflows/{id}` | Charger, enregistrer |
| POST | `/workflows/{id}/validate` | Erreurs par bloc |
| POST | `/workflows/{id}/runs` | Démarrer (`{"message": "..."}`) |
| GET | `/workflows/{id}/runs` | Historique |
| GET | `/runs/{run_id}` | Détail, événements et journal des outils |
| GET | `/runs/{run_id}/events` | Flux SSE : `node_start`, `tool_call`, `tool_result`, `interrupt`, `decision`, `message`, `error`, `end` |
| POST | `/runs/{run_id}/decision` | `{"approve": true}` ou `false` |

Les mêmes routes existent sous `/api/v1` (utilisé par l'interface).

## Sécurité des outils

- Les racines des blocs doivent se trouver dans `workspace/` ; le modèle ne les choisit jamais.
- Chemins absolus, lettres de lecteur, `..` et liens symboliques sortants refusés.
- Liste blanche d'extensions, lecture texte limitée à 20 Ko, plages Excel limitées à 500 lignes.
- Les fonctions non autorisées par le bloc ne sont pas exposées au modèle.
- Validation humaine avant chaque écriture ; un refus ou une erreur abandonne les appels suivants du même message.
- Ni création de classeur ni déplacement n'écrasent un fichier existant.
- Chaque appel est journalisé (workflow, exécution, fonction, arguments, durée, résultat).

## Scénario de démonstration

1. Cliquer sur **🎓 Scénario démo**.
2. Envoyer : *« Calcule la moyenne de chaque étudiant, ajoute une colonne Moyenne, crée resultats.xlsx
   avec le classement, puis range les anciens fichiers dans un dossier archives »*.
3. Approuver les écritures. Les fichiers sont dans `workspace/data/`.

Pour rejouer le scénario :

```powershell
cd backend
python -m app.reset_demo
```

Avec la mémoire activée, l'agent se souvient des exécutions précédentes du même workflow : après une
réinitialisation, désactiver la mémoire ou créer un nouveau workflow (➕ Nouveau puis Importer).

## Limites

- Un seul bloc de chaque type par workflow.
- openpyxl ne recalcule pas les formules : seules les valeurs en cache sont lues.
- Avec `allow_calculations`, Tool01 ajoute `excel_ajouter_moyennes` et `excel_creer_classement` : Python
  calcule, le modèle enchaîne. Sans cette option, les calculs sont faits par le modèle.
- Pas d'authentification : application prévue pour un poste local.

## Rapport

[docs/rapport.pdf](docs/rapport.pdf), source dans `docs/rapport.html`.
