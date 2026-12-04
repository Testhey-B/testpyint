---
name: hil-jira-generator
description: >-
  Generate structured Jira Bug tickets from failed HIL tests (KO) in a JUnit XML report
  or the built-in HIL simulator, enriched with bench YAML hardware info and AI/heuristic diagnosis.
  Exports to Jira CSV or Jira REST JSON (issueUpdates).
---

# HIL Jira Ticket Generator

## Goal
Create structured Jira `Bug` tickets for every `FAILED` or `ERROR` test in a HIL campaign.

## When to Use
Use this skill when the user asks to:
- Generate Jira tickets from a JUnit XML report or from the HIL simulator.
- Export HIL failures to Jira CSV or Jira REST JSON (`issueUpdates`).
- Format bug reports with hardware environment details and root-cause analysis.

## Inputs
- Source (pick one):
  - `--junit <PATH>`: Path to JUnit XML report (e.g., `junit_report.xml`).
  - `--simulate`: Use the built-in 40-test / 5-KO HIL simulator (no JUnit file needed).
- `--bench <PATH>`: Path to bench YAML (default: `samples/paillasse_hil_01.yaml`).
- `--project-key <KEY>`: Jira project key (default: `HIL`).
- `--json <PATH>`: Optional output file for Jira REST JSON (`issueUpdates`).
- `--csv <PATH>`: Optional output file for Jira CSV.

## Steps
1. Choose the command based on the user request:
   - **IF the user provides a JUnit XML file**:
     ```powershell
     .\.venv\Scripts\python.exe .agents/skills/hil-jira-generator/scripts/generate_jira.py --junit <JUNIT_PATH> --bench samples/paillasse_hil_01.yaml --project-key HIL
     ```
   - **IF the user wants a simulation / has no JUnit file**:
     ```powershell
     .\.venv\Scripts\python.exe .agents/skills/hil-jira-generator/scripts/generate_jira.py --simulate --bench samples/paillasse_hil_01.yaml --project-key HIL
     ```
2. If the user asks for exported files, add `--json jira_tickets.json` and/or `--csv jira_tickets.csv`.
3. Run the command in PowerShell and check exit code `0`.
4. Report the generated tickets and any exported file paths.

## Rules
- Do NOT manually write Jira JSON or CSV. Always run `generate_jira.py`.
- Priority mapping (handled by script):
  - `Bug logiciel` -> `Highest`
  - `Défaillance matérielle / banc` or `Timeout réseau` -> `High`
  - `Problème de configuration` / other -> `Medium`
- Each ticket includes: `issue_key` (`<KEY>-101`, ...), `summary`, `priority`, `labels`, `environment` (bench, location, IP, S/N, firmware, status), and Jira-formatted `description`.

## Output Format
1. Summary line: `Campaign | Total | KO | Tickets generated`
2. Bullet list of tickets:
   - `<issue_key>` [`<priority>`] `<summary>` (Req: `<requirement_id>`, Eq: `<equipment_id>`)
3. Exported file paths (if `--json` or `--csv` was used).
