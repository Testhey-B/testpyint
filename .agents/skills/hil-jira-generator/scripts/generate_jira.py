"""CLI script for the hil-jira-generator skill."""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.ai_analyzer import analyze_failed_tests  # noqa: E402
from app.core.ci_runner import build_simulated_junit_xml  # noqa: E402
from app.core.jira_handler import (  # noqa: E402
    build_jira_tickets_from_run,
    export_jira_csv,
    export_jira_json,
)
from app.core.junit_parser import parse_junit_xml  # noqa: E402
from app.core.yaml_parser import parse_bench_yaml  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Jira Bug tickets from HIL JUnit KO results.")
    parser.add_argument("--junit", type=Path, help="Path to JUnit XML report.")
    parser.add_argument("--simulate", action="store_true", help="Use built-in 40-test / 5-KO HIL simulator.")
    parser.add_argument("--campaign", default="HIL_Skill_Campaign", help="Campaign name for simulator mode.")
    parser.add_argument("--bench", type=Path, default=PROJECT_ROOT / "samples" / "paillasse_hil_01.yaml", help="Path to bench YAML.")
    parser.add_argument("--project-key", default="HIL", help="Jira project key (default: HIL).")
    parser.add_argument("--json", type=Path, help="Optional output path for Jira REST JSON (issueUpdates).")
    parser.add_argument("--csv", type=Path, help="Optional output path for Jira CSV.")
    args = parser.parse_args()

    if not args.junit and not args.simulate:
        parser.error("Provide --junit <file> or --simulate.")

    bench = parse_bench_yaml(args.bench.read_text(encoding="utf-8")) if args.bench.exists() else None
    if args.simulate:
        if bench is None:
            raise ValueError(f"Bench YAML required for --simulate: {args.bench}")
        junit_xml = build_simulated_junit_xml(bench, args.campaign)
    else:
        junit_xml = args.junit.read_text(encoding="utf-8")

    summary = parse_junit_xml(junit_xml)
    analyses = analyze_failed_tests(summary.tests, bench=bench)
    tickets = build_jira_tickets_from_run(
        summary=summary,
        analyses=analyses,
        bench=bench,
        project_key=args.project_key,
    )

    print(f"Campagne : {summary.suite_name} | Total={summary.total} | KO={summary.failed + summary.errors} | Tickets={len(tickets)}")
    for t in tickets:
        print(f"- {t.issue_key} [{t.priority}] {t.summary} (Req: {t.requirement_id or 'N/A'}, Eq: {t.equipment_id or 'N/A'})")

    if args.json:
        args.json.write_text(export_jira_json(tickets), encoding="utf-8")
        print(f"Export JSON écrit : {args.json}")
    if args.csv:
        args.csv.write_text(export_jira_csv(tickets), encoding="utf-8")
        print(f"Export CSV écrit : {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
