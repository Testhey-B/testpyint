---
name: hil-ko-analyzer
description: >-
  Analyze failed HIL tests (KO) from a JUnit XML report and a bench YAML config.
  Classify root cause (Bug logiciel, Défaillance matérielle / banc, Problème de configuration, Timeout réseau),
  suggest a fix, and optionally export Jira tickets or JSON.
---

# HIL KO Analyzer

## Goal
Analyze `FAILED` and `ERROR` tests from a HIL JUnit XML file using the bench YAML topology.

## When to Use
Use this skill when the user asks to:
- Analyze failed (`KO`, `FAILED`, `ERROR`) tests in a JUnit XML file (e.g., `junit_results.xml`, `junit_report.xml`).
- Find the root cause of a HIL bench failure.
- Classify failures into standard categories and suggest fixes.

## Inputs
- `--junit`: Path to JUnit XML file (required).
- `--bench`: Path to bench YAML file (default: `samples/paillasse_hil_01.yaml`).
- `--jira-json`: Optional output path for Jira JSON.
- `--jira-csv`: Optional output path for Jira CSV.

## Steps
1. Find the JUnit XML path and bench YAML path. If the user did not specify a bench file, use `samples/paillasse_hil_01.yaml`.
2. Run this exact command in PowerShell:
   ```powershell
   .\.venv\Scripts\python.exe .agents/skills/hil-ko-analyzer/scripts/analyze_ko.py --junit <JUNIT_PATH> --bench <BENCH_PATH>
   ```
3. Optional: If the user also wants Jira export files, append `--jira-json jira_ko.json` and/or `--jira-csv jira_ko.csv`.
4. Read the script output and present the results using the Output Format below.

## Rules
- Do NOT invent root causes. Always use the script output.
- Analyzer mode is automatic:
  - If `OPENAI_API_KEY` is set in `.env`: uses the configured LLM.
  - If `OPENAI_API_KEY` is empty: uses the offline heuristic engine (`app/core/ai_analyzer.py`).
- Standard KO categories (returned by the script):
  - `Bug logiciel`: Software or firmware assertion failed.
  - `Défaillance matérielle / banc`: Hardware/bus fault (e.g., CAN-FD frame loss, `degraded`/`offline` equipment).
  - `Problème de configuration`: Wrong port, baudrate, or YAML parameter.
  - `Timeout réseau`: Socket, DoIP, UDS, or SCPI timeout.

## Output Format
For each failed test, list:
- **Test**: `<test_name>`
- **Equipment**: `<equipment_id>`
- **Category**: `<category>`
- **Root Cause**: `<root_cause>`
- **Recommended Fix**: `<corrective_action>`
