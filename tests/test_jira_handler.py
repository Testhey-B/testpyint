"""Unit tests for Jira KO ticket generation, JSON/CSV export, and REST endpoint."""

import csv
import io
import json
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.ai_analyzer import analyze_failed_tests
from app.core.ci_runner import build_simulated_junit_xml
from app.core.jira_handler import build_jira_tickets_from_run, export_jira_csv, export_jira_json
from app.core.junit_parser import parse_junit_xml
from app.main import register_api_routes
from app.models.database import init_db
from app.models.schemas import BenchConfig


def test_build_jira_tickets_and_exports(sample_bench: BenchConfig) -> None:
    junit_xml = build_simulated_junit_xml(sample_bench, "Jira_Test_Campaign")
    summary = parse_junit_xml(junit_xml)
    analyses = analyze_failed_tests(summary.tests, bench=sample_bench)

    tickets = build_jira_tickets_from_run(summary, analyses, bench=sample_bench, project_key="HIL")
    assert len(tickets) == 5
    assert tickets[0].issue_key == "HIL-101"
    assert tickets[1].issue_key == "HIL-102"
    assert tickets[0].issue_type == "Bug"
    assert "HIL-BENCH-01" in tickets[0].summary
    assert "Analyse Intelligente (IA)" in tickets[0].description

    # JSON export
    payload = json.loads(export_jira_json(tickets))
    assert "issueUpdates" in payload
    assert len(payload["issueUpdates"]) == 5
    assert payload["issueUpdates"][0]["fields"]["project"]["key"] == "HIL"

    # CSV export
    csv_text = export_jira_csv(tickets)
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0] == ["Summary", "Issue Type", "Priority", "Labels", "Environment", "Description"]
    assert len(rows) == 6


def test_jira_export_endpoint(tmp_path, sample_bench: BenchConfig) -> None:
    init_db(f"sqlite:///{tmp_path / 'jira_api.db'}")
    test_app = FastAPI()
    register_api_routes(test_app)
    client = TestClient(test_app)

    junit_xml = build_simulated_junit_xml(sample_bench, "Jira_API")
    resp_json = client.post(
        "/api/jira/export",
        json={"junit_xml": junit_xml, "project_key": "ECU", "export_format": "json"},
    )
    assert resp_json.status_code == 200
    assert resp_json.json()["issueUpdates"][0]["fields"]["project"]["key"] == "ECU"

    resp_csv = client.post(
        "/api/jira/export",
        json={"junit_xml": junit_xml, "project_key": "ECU", "export_format": "csv"},
    )
    assert resp_csv.status_code == 200
    assert "Summary" in resp_csv.text
