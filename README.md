# HIL-Twin & Polarion ALM POC (100% Python)

Plateforme web de gestion visuelle de bancs de tests matériels (**HIL / Paillasses**), génération de pipelines **CI-as-Code** (GitLab CI & Jenkins), analyse intelligente des **KO** par IA et traçabilité ALM **Siemens Polarion (ReqIF)**.

## Architecture du Projet

```text
├── app/
│   ├── main.py                # Point d'entrée FastAPI + NiceGUI
│   ├── config.py              # Configuration Pydantic Settings (.env)
│   ├── models/
│   │   ├── schemas.py         # Schémas Pydantic v2 (Bench, CI, JUnit, IA, ReqIF)
│   │   └── database.py        # Modèles SQLAlchemy + SQLite
│   ├── core/
│   │   ├── yaml_parser.py     # Parsing/Validation stricte YAML <-> Jumeau Numérique
│   │   ├── ci_generator.py    # Générateur .gitlab-ci.yml & Jenkinsfile
│   │   ├── ci_runner.py       # Connecteurs GitLab/Jenkins + Simulateur HIL intégré
│   │   ├── junit_parser.py    # Parseur JUnit XML
│   │   ├── ai_analyzer.py     # Analyseur KO via SDK OpenAI (ou fallback heuristique)
│   │   └── reqif_handler.py   # Parseur/Exporteur OMG ReqIF & calcul de couverture
│   └── ui/
│       ├── theme.py           # Thème Dark Mode Ingénierie
│       ├── bench_twin.py      # Plan 2D interactif + CodeMirror YAML + Drawer specs
│       ├── ci_panel.py        # Génération & lancement pipeline temps réel
│       ├── analysis_panel.py  # Tableau de bord JUnit & cartes diagnostic IA
│       └── polarion_panel.py  # Import/Export ReqIF & matrice de couverture
├── samples/
│   ├── paillasse_hil_01.yaml
│   └── sample_polarion_export.reqif
├── tests/
│   ├── conftest.py
│   ├── test_yaml_parser.py
│   ├── test_ci_generator.py
│   ├── test_reqif_handler.py
│   ├── test_ai_analyzer.py
│   └── test_api_endpoints.py
├── Dockerfile
├── docker-compose.yml
├── .gitlab-ci.yml
├── .env.example
└── requirements.txt
```

## Démarrage Rapide

```bash
cp .env.example .env
pip install -r requirements.txt
python -m app.main
```

Ouvrir ensuite [http://localhost:8080](http://localhost:8080).

### Via Docker Compose

```bash
docker compose up --build
```

## Exécution des Tests Unitaires

```bash
pytest --cov=app --cov-report=term-missing -v
```
