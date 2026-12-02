# HIL-Twin & Polarion ALM — Guide Utilisateur

Plateforme web **100 % Python** (NiceGUI + FastAPI) pour piloter vos **bancs de tests matériels (HIL / Paillasses)**, générer vos pipelines **CI-as-Code**, diagnostiquer automatiquement les **KO par IA**, assurer la traçabilité **Siemens Polarion (ReqIF / Doc-as-Code)** et exporter vos anomalies vers **Jira**.

---

## Vue d'ensemble du Workflow

```text
  [1. Paillasse 2D & YAML] ──▶ [2. Pipeline CI-as-Code] ──▶ [3. Analyse IA des KO]
                                      │                              │
                                      ▼                              ▼
                        [4. Polarion LiveDoc & ReqIF]     [5. Tickets Jira (CSV/JSON)]
```

---

## Démarrage Rapide (2 minutes)

### Option 1 : En local (Windows PowerShell)

```powershell
# 1. Créer l'environnement virtuel (si pas déjà fait)
python -m venv .venv

# 2. Installer les dépendances
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Lancer l'application
.\.venv\Scripts\python.exe -m app.main
```

Ouvrez ensuite **[http://localhost:8080](http://localhost:8080)** dans votre navigateur.

### Option 2 : Avec Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

---

## Comment utiliser l'Interface Web

L'écran est divisé en deux zones :
- **À gauche :** le **Jumeau Numérique 2D** de votre paillasse matérielle.
- **À droite :** un espace à **5 onglets** pour configurer, lancer les tests, analyser les erreurs et exporter vers Polarion / Jira.

### 1. Jumeau Numérique 2D & Éditeurs YAML
- **Visualiser la paillasse :** Chaque équipement (`alimentation`, `carte_cible`, `oscilloscope`, `sonde`) apparaît à sa position `(x, y)` avec son adresse IP, son voyant d'état (`ONLINE`, `DEGRADED`, `OFFLINE`) et ses câblages.
- **Inspecter et modifier un équipement :** Cliquez sur n'importe quelle carte de la grille pour ouvrir le **panneau latéral droit**. Vous y trouverez **deux éditeurs YAML éditables** :
  1. **Paramètres Objet & Réseau :** `id`, `name`, `ip_address`, `serial_number`, `firmware_version`, `status`, `position`, `capabilities`.
  2. **Spécifications Techniques (`specs`) :** ports SCPI/CAN/Modbus, tensions, débits, etc.
  - Modifiez une valeur puis cliquez sur **Appliquer les modifications YAML** : la grille 2D et le YAML global se mettent à jour immédiatement (avec blocage en cas de conflit d'IP ou de coordonnées hors grille).
- **Déplacer un équipement :** Cliquez sur l'icône de déplacement (`open_with`) sur une carte (ou **Déplacer** dans le panneau latéral), puis cliquez sur une case libre de la grille.

### 2. Onglet « CI-as-Code » (GitLab CI, Jenkins, GitHub Actions)
1. Choisissez votre moteur : **GitLab CI** (`.gitlab-ci.yml`), **Jenkins** (`Jenkinsfile`) ou **GitHub Actions** (`hil-ci.yml`).
2. Saisissez le nom de votre campagne de tests (ex. `HIL_Powertrain_Regression`).
3. Cliquez sur **Générer Pipeline** : les IPs, ports et numéros de série de la paillasse sont automatiquement injectés dans les variables d'environnement.
4. Cliquez sur **Lancer Pipeline** :
   - Sans serveur externe configuré, le **simulateur HIL intégré** exécute la campagne en temps réel, affiche les logs et génère un rapport `junit_results.xml` avec des tests `PASSED` et `FAILED` (KO).
   - **Connexion GitHub Actions :** dépliez l'accordéon **Connexion GitHub Actions**, saisissez `Owner`, `Repository` et votre `GitHub Token (PAT)` puis cliquez sur **Récupérer Runs GitHub** pour afficher les derniers résultats réels.

### 3. Onglet « Analyse IA & KO »
À la fin de chaque campagne, cet onglet affiche :
- Les compteurs **Total / PASSED / FAILED / Durée** et la barre de progression.
- Pour chaque test en **KO**, une **carte de diagnostic structurée** contenant :
  - **Catégorie** (`Bug logiciel`, `Défaillance matérielle / banc`, `Problème de configuration`, `Timeout réseau`).
  - **Cause racine probable**.
  - **Action corrective recommandée**.
- *Note :* Sans clé API LLM dans `.env`, l'application utilise automatiquement un **moteur heuristique hors-ligne**.

### 4. Onglet « Polarion ReqIF » (Simulateur LiveDoc & Doc-as-Code)
- **Tester en 1 clic :** Cliquez sur **Simuler Campagne & Sync** pour exécuter une campagne simulée et voir immédiatement les **Work Items Polarion** passer en `Passed` / `Failed` avec les liens `verifies ← <nom_du_test>` et les commentaires d'analyse IA.
- **Importer un fichier :** Cliquez sur **Importer .reqif ou .json** pour charger :
  - Un export **OMG ReqIF** (`.reqif` / `.xml`) issu de Siemens Polarion.
  - Ou un fichier **JSON Doc-as-Code** (`.json`) pour le visualiser exactement comme dans Polarion LiveDoc.
- **Exporter :**
  - **Télécharger ReqIF enrichi :** génère `polarion_enriched_results.reqif` prêt à être réimporté dans Polarion.
  - **Doc-as-Code JSON :** exporte `reqif_doc_as_code.json` (schéma structuré versionnable dans Git).
  - **Doc-as-Code MD :** exporte `TRACEABILITY_SPEC.md` (tableau Markdown de traçabilité).

### 5. Onglet « Tickets Jira » (Visualiseur & Export KO)
- **Générer les tickets :** Les tests KO détectés créent automatiquement des tickets `Bug` (ou cliquez sur **Simuler KO → Jira** pour prévisualiser).
- **Personnaliser :** Modifiez la **Clé Projet Jira** (ex. `HIL`, `ECU`).
- **Exporter vers Jira :**
  - **Copier Description :** copie le résumé, l'environnement matériel et la description formatée **Jira Wiki Markup** dans le presse-papiers.
  - **Exporter Jira CSV :** télécharge un fichier `.csv` importable directement dans Jira (*Issues → Import Issues from CSV*).
  - **Exporter Jira JSON (API) :** télécharge le payload officiel `issueUpdates` pour l'API REST Jira.

---

## Configuration Optionnelle (`.env`)

Copiez [.env.example](file:///c:/Users/brian/Documents/Project/poc%20polarion/.env.example) vers `.env` pour connecter vos outils réels :

| Variable(s) | Rôle |
| :--- | :--- |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` | Active l'analyse IA via OpenAI ou un LLM local (Ollama / LM Studio). |
| `GITLAB_URL`, `GITLAB_TOKEN`, `GITLAB_PROJECT_ID` | Déclenche de vraies pipelines sur votre serveur GitLab. |
| `JENKINS_URL`, `JENKINS_USER`, `JENKINS_TOKEN`, `JENKINS_JOB_NAME` | Déclenche un job sur votre serveur Jenkins. |
| `GITHUB_TOKEN`, `GITHUB_OWNER`, `GITHUB_REPO` | Récupère les runs réels depuis GitHub Actions. |
| `POLARION_URL`, `POLARION_TOKEN`, `POLARION_PROJECT_ID` | Paramètres de connexion Siemens Polarion ALM. |

---

## API REST Intégrée (FastAPI)

Documentation interactive Swagger disponible sur `http://localhost:8080/docs` lorsque le serveur tourne :

| Méthode & Route | Description |
| :--- | :--- |
| `GET /api/health` | Vérification de santé du service |
| `GET /api/benches` | Liste des paillasses enregistrées en SQLite |
| `POST /api/benches/validate` | Valide un YAML de paillasse |
| `POST /api/benches/save` | Sauvegarde un YAML de paillasse en base |
| `POST /api/ci/generate` | Génère `.gitlab-ci.yml`, `Jenkinsfile` ou `hil-ci.yml` |
| `POST /api/ci/run` | Lance ou simule une campagne CI |
| `GET /api/github/runs` | Liste les derniers runs GitHub Actions |
| `POST /api/polarion/coverage` | Calcule la matrice de couverture ReqIF / JUnit |
| `POST /api/polarion/sync` | Retourne le fichier `.reqif` enrichi |
| `POST /api/polarion/reqif-to-json` | Convertit un `.reqif` en JSON Doc-as-Code |
| `POST /api/jira/export` | Exporte les tickets KO en JSON ou CSV Jira |

---

## Tests Unitaires & Pipelines CI du Dépôt

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing -v
```

Le dépôt inclut les pipelines prêtes à l'emploi pour :
- **GitHub Actions :** [.github/workflows/ci.yml](file:///c:/Users/brian/Documents/Project/poc%20polarion/.github/workflows/ci.yml)
- **GitLab CI :** [.gitlab-ci.yml](file:///c:/Users/brian/Documents/Project/poc%20polarion/.gitlab-ci.yml)
- **Jenkins :** [Jenkinsfile](file:///c:/Users/brian/Documents/Project/poc%20polarion/Jenkinsfile)
