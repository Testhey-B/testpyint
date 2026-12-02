"""Unit tests for OMG ReqIF parsing, coverage calculation, and enriched ReqIF export."""

import json
from lxml import etree

from app.core.ci_runner import build_simulated_junit_xml
from app.core.junit_parser import parse_junit_xml
from app.core.reqif_handler import (
    compute_coverage,
    export_doc_as_code_json,
    export_doc_as_code_markdown,
    export_enriched_reqif,
    parse_doc_as_code_json,
    parse_reqif,
)
from app.models.schemas import AIKOAnalysis, BenchConfig, KOCategory


def test_parse_sample_reqif(sample_reqif_xml: str) -> None:
    reqs = parse_reqif(sample_reqif_xml)
    assert len(reqs) == 16
    assert reqs[0].req_id == "REQ-HIL-001"
    assert reqs[0].verification_status == "Not Run"
    assert reqs[15].req_id == "REQ-HIL-016"


def test_compute_coverage_exact_rates(sample_bench: BenchConfig, sample_reqif_xml: str) -> None:
    reqs = parse_reqif(sample_reqif_xml)
    junit_xml = build_simulated_junit_xml(sample_bench, "HIL_Test")
    summary = parse_junit_xml(junit_xml)

    analyses = [
        AIKOAnalysis(
            test_name="test_req_hil_002_can_fd_5mbps_zero_loss",
            equipment_id="PROBE-CAN-01",
            category=KOCategory.HARDWARE_FAILURE,
            root_cause="Terminaison CAN-FD incorrecte",
            corrective_action="Vérifier résistance 120 Ohm",
            source="heuristic",
        )
    ]

    report = compute_coverage(reqs, summary, analyses)
    # 40 tests in simulated JUnit cover REQ-HIL-001..015 out of 16 requirements; REQ-HIL-016 is Not Run
    assert report.total_requirements == 16
    assert report.covered_requirements == 15
    assert report.passed_requirements == 10
    assert report.failed_requirements == 5
    assert report.not_run_requirements == 1
    assert report.coverage_rate_pct == round((15 / 16) * 100, 2)
    assert report.pass_rate_pct == round((10 / 15) * 100, 2)


def test_export_enriched_reqif_is_valid_xml_with_updated_statuses(
    sample_bench: BenchConfig, sample_reqif_xml: str
) -> None:
    reqs = parse_reqif(sample_reqif_xml)
    summary = parse_junit_xml(build_simulated_junit_xml(sample_bench, "HIL_Test"))
    report = compute_coverage(reqs, summary)

    enriched_xml = export_enriched_reqif(sample_reqif_xml, report)
    # Validate XML well-formedness and re-parseability
    root = etree.fromstring(enriched_xml.encode("utf-8"))
    assert root.tag.endswith("REQ-IF")

    reparsed = parse_reqif(enriched_xml)
    status_by_id = {r.req_id: r.verification_status for r in reparsed}
    assert status_by_id["REQ-HIL-001"] == "Passed"
    assert status_by_id["REQ-HIL-002"] == "Failed"
    assert status_by_id["REQ-HIL-016"] == "Not Run"


def test_doc_as_code_json_and_markdown_export(
    sample_bench: BenchConfig, sample_reqif_xml: str
) -> None:
    reqs = parse_reqif(sample_reqif_xml)
    summary = parse_junit_xml(build_simulated_junit_xml(sample_bench, "DocAsCode_Run"))
    report = compute_coverage(reqs, summary)

    json_str = export_doc_as_code_json(sample_reqif_xml, coverage=report)
    data = json.loads(json_str)
    assert data["schema_version"] == "1.0"
    assert data["document"]["repository_id"] == "HIL_ECU_VALIDATION"
    assert data["summary"]["total_requirements"] == 16
    assert data["summary"]["covered_requirements"] == 15
    assert len(data["requirements"]) == 16

    md_str = export_doc_as_code_markdown(sample_reqif_xml, coverage=report)
    assert "# Spécifications Système HIL VCU-Gen4" in md_str
    assert "`REQ-HIL-001`" in md_str
    assert "**Passed**" in md_str

    reparsed_doc = parse_doc_as_code_json(json_str)
    assert len(reparsed_doc.requirements) == 16
    assert reparsed_doc.requirements[0].verification_status == "Passed"
