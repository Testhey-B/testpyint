---
name: hil-jira-generator
description: >-
  Génère des tickets Bug Jira structurés à partir des tests en échec (KO) d'une campagne HIL
  (rapport JUnit XML ou simulateur intégré) et de la configuration YAML de la paillasse.
  Enrichit chaque ticket avec le diagnostic IA/heuristique, la priorité, l'environnement matériel
  et exporte en Jira CSV ou JSON REST (issueUpdates).
---

# HIL Jira Ticket Generator Skill

Ce skill encapsule la génération et l'export de tickets **Bug Jira** à partir des cas de test en échec (`FAILED` / `ERROR`) d'une campagne HIL.

## Quand utiliser ce skill

Activez ce skill lorsque l'utilisateur demande :
- De générer des tickets Jira à partir d'un rapport JUnit XML (`junit_report.xml`, `junit_results.xml`) ou d'une simulation HIL.
- D'exporter des anomalies HIL au format **Jira CSV** ou **Jira REST JSON (`issueUpdates`)**.
- De rédiger ou formater des tickets Jira enrichis avec le contexte matériel (paillasse, IP, S/N, firmware) et l'analyse de cause racine.

## Procédure de génération

1. **Identifier les entrées :**
   - Rapport JUnit XML (ex. `junit_report.xml`) **ou** option `--simulate` pour générer la campagne simulée (40 tests dont 5 KO).
   - Configuration YAML de la paillasse (ex. `samples/paillasse_hil_01.yaml`).
   - Clé projet Jira (par défaut `HIL`, configurable via `--project-key`).

2. **Exécuter le script du skill :**
   ```powershell
   .\.venv\Scripts\python.exe .agents/skills/hil-jira-generator/scripts/generate_jira.py --junit junit_report.xml --bench samples/paillasse_hil_01.yaml --project-key HIL --json jira_tickets.json --csv jira_tickets.csv
   ```
   Ou en mode simulateur (sans fichier JUnit préalable) :
   ```powershell
   .\.venv\Scripts\python.exe .agents/skills/hil-jira-generator/scripts/generate_jira.py --simulate --bench samples/paillasse_hil_01.yaml --project-key HIL --json jira_tickets.json --csv jira_tickets.csv
   ```

3. **Règles de construction des tickets :**
   - **Analyse préalable** : `analyze_failed_tests` utilise le LLM configuré (`OPENAI_API_KEY` dans `.env`) ou bascule automatiquement sur le moteur heuristique hors-ligne (`app/core/ai_analyzer.py`).
   - **Priorité automatique** :
     - `Bug logiciel` → `Highest`
     - `Défaillance matérielle / banc` ou `Timeout réseau` → `High`
     - `Problème de configuration` / autre → `Medium`
   - **Champs inclus** : `issue_key` (`<KEY>-101`, ...), `summary`, `priority`, `labels` (`hil-auto-ko`, `<bench_id>`, `<req_id>`, `<equipment_id>`), `environment` (paillasse, localisation, IP, S/N, firmware, état), et `description` en markup Jira (`h2.`, `{code:python}`).

4. **Restitution à l'utilisateur :**
   - Afficher le récapitulatif des tickets générés (clé, priorité, résumé, exigence liée, équipement).
   - Indiquer les chemins des fichiers exportés (`.json` / `.csv`) s'ils ont été demandés.
