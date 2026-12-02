---
name: hil-ko-analyzer
description: >-
  Analyse intelligente des tests en échec (KO) d'une campagne HIL à partir d'un rapport JUnit XML
  et de la configuration YAML de la paillasse. Classifie la cause racine (Bug logiciel, Défaillance
  matérielle / banc, Problème de configuration, Timeout réseau), recommande une action corrective
  et génère optionnellement des tickets Jira ou un rapport JSON.
---

# HIL KO Analyzer Skill

Ce skill encapsule la procédure d'analyse des échecs (**KO**) sur bancs de tests matériels (**HIL / Paillasses**) à partir des rapports `JUnit XML` et de la topologie YAML du banc.

## Quand utiliser ce skill

Activez ce skill lorsque l'utilisateur demande :
- D'analyser des tests `FAILED` / `ERROR` dans un fichier `junit_results.xml` ou `junit_report.xml`.
- D'identifier la cause racine matérielle, réseau, de configuration ou logicielle d'un KO sur une paillasse HIL.
- De générer un diagnostic structuré ou des tickets Jira prêts à l'import à partir des KO d'une campagne.

## Procédure d'analyse

1. **Collecter les entrées :**
   - Rapport JUnit XML (ex. `junit_results.xml`).
   - Configuration YAML de la paillasse (ex. `samples/paillasse_hil_01.yaml`) pour enrichir le diagnostic avec les IP, firmwares, numéros de série et statuts matériels.

2. **Exécuter l'analyseur Python du projet :**
   ```powershell
   .\.venv\Scripts\python.exe .agents/skills/hil-ko-analyzer/scripts/analyze_ko.py --junit junit_results.xml --bench samples/paillasse_hil_01.yaml
   ```
   - Si `OPENAI_API_KEY` est défini dans `.env`, l'analyseur interroge le LLM configuré (`OPENAI_BASE_URL` / `OPENAI_MODEL`).
   - Sinon, il bascule automatiquement sur le **moteur heuristique hors-ligne** (`app/core/ai_analyzer.py`).

3. **Catégories de KO standardisées :**
   - `Bug logiciel` : assertion applicative ou firmware échouée.
   - `Défaillance matérielle / banc` : perte de trames CAN-FD, défaut de terminaison, équipement en état `degraded`/`offline`.
   - `Problème de configuration` : incohérence de port, débit ou variable YAML.
   - `Timeout réseau` : latence socket / DoIP / SCPI dépassée.

4. **Restitution & Actions (optionnel) :**
   - Présenter pour chaque KO : **Test**, **Équipement**, **Catégorie**, **Cause racine probable** et **Action corrective recommandée**.
   - Pour exporter directement les KO en tickets Jira, ajouter `--jira-json jira_ko.json` ou `--jira-csv jira_ko.csv`.
