"""CLI helper for the hil-ko-analyzer skill."""

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[4]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.ai_analyzer import analyze_failed_tests  # noqa: E402
from app.core.ci_runner import build_simulated_junit_xml  # noqa: E402
from app.core.jira_handler import build_jira_tickets_from_run, export_jira_csv, export_jira_json  # noqa: E402
from app.core.junit_parser import parse_junit_xml  # noqa: E402
from app.core.yaml_parser import parse_bench_yaml  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyse des KO d'une campagne HIL (JUnit XML + YAML paillasse).")
    parser.add_argument("--junit", type=Path, help="Chemin vers le fichier JUnit XML (sinon simule une campagne).")
    parser.add_argument("--bench", type=Path, default=ROOT_DIR / "samples" / "paillasse_hil_01.yaml", help="YAML de la paillasse.")
    parser.add_argument("--jira-json", type=Path, help="Exporte les KO en JSON Jira (issueUpdates).")
    parser.add_argument("--jira-csv", type=Path, help="Exporte les KO en CSV Jira.")
    args = parser.parse_args()

    bench = parse_bench_yaml(args.bench.read_text(encoding="utf-8")) if args.bench.exists() else None

    if args.junit and args.junit.exists():
        junit_xml = args.junit.read_text(encoding="utf-8")
    else:
        if bench is None:
            raise SystemExit("Fournissez --junit ou un fichier --bench valide pour simuler une campagne.")
        junit_xml = build_simulated_junit_xml(bench, "Skill_KO_Analysis")

    summary = parse_junit_xml(junit_xml)
    analyses = analyze_failed_tests(summary.tests, bench=bench)

    output = {
        "suite_name": summary.suite_name,
        "total": summary.total,
        "passed": summary.passed,
        "failed": summary.failed + summary.errors,
        "analyses": [a.model_dump(mode="json") for a in analyses],
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))

    if args.jira_json or args.jira_csv:
        tickets = build_jira_tickets_from_run(summary, analyses, bench=bench)
        if args.jira_json:
            args.jira_json.write_text(export_jira_json(tickets), encoding="utf-8")
        if args.jira_csv:
            args.jira_csv.write_text(export_jira_csv(tickets), encoding="utf-8")


if __name__ == "__main__":
    main()
