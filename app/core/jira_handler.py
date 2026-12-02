"""Jira ticket builder, visualizer formatter, and CSV/JSON exporter for detected KO tests."""

import csv
import io
import json
from typing import Any

from app.models.schemas import (
    AIKOAnalysis,
    BenchConfig,
    Equipment,
    JiraTicket,
    JUnitSummary,
    KOCategory,
    TestCaseResult,
)


def _find_equipment(bench: BenchConfig | None, equipment_id: str | None) -> Equipment | None:
    if not bench or not equipment_id:
        return None
    for eq in bench.equipments:
        if eq.id == equipment_id:
            return eq
    return None


def _priority_from_category(category: KOCategory | None) -> str:
    if category == KOCategory.SOFTWARE_BUG:
        return "Highest"
    if category in (KOCategory.HARDWARE_FAILURE, KOCategory.NETWORK_TIMEOUT):
        return "High"
    return "Medium"


def build_jira_ticket_from_ko(
    test: TestCaseResult,
    analysis: AIKOAnalysis | None = None,
    bench: BenchConfig | None = None,
    project_key: str = "HIL",
    issue_number: int = 101,
) -> JiraTicket:
    """Create a structured, export-ready Jira Bug ticket from a failed test and its AI analysis."""
    bench_id = bench.bench_id if bench else "HIL-BENCH"
    equipment = _find_equipment(bench, test.equipment_id)
    cat_label = analysis.category.value if analysis else "Anomalie Test HIL"
    priority = _priority_from_category(analysis.category if analysis else None)

    env_parts = [f"Paillasse: {bench_id}"]
    if bench:
        env_parts.append(f"Localisation: {bench.location}")
    if equipment:
        env_parts.append(
            f"Équipement: {equipment.id} ({equipment.name}) | IP: {equipment.ip_address} | "
            f"S/N: {equipment.serial_number} | FW: {equipment.firmware_version} | État: {equipment.status.value}"
        )
    elif test.equipment_id:
        env_parts.append(f"Équipement: {test.equipment_id}")
    environment = " | ".join(env_parts)

    desc_lines = [
        "h2. Résumé de l'échec (KO)",
        f"* *Test en échec :* {{{{{test.name}}}}}",
        f"* *Classe :* {{{{{test.classname}}}}}",
        f"* *Exigence Polarion :* {test.requirement_id or 'N/A'}",
        f"* *Équipement concerné :* {test.equipment_id or 'N/A'}",
        f"* *Message d'erreur :* {test.failure_message or 'N/A'}",
        "",
    ]

    if analysis:
        desc_lines.extend(
            [
                "h2. Analyse Intelligente (IA)",
                f"* *Catégorie :* {analysis.category.value}",
                f"* *Cause racine probable :* {analysis.root_cause}",
                f"* *Action corrective recommandée :* {analysis.corrective_action}",
                "",
            ]
        )

    if test.stacktrace:
        desc_lines.extend(
            [
                "h2. Stacktrace & Logs",
                "{code:python}",
                test.stacktrace,
                "{code}",
            ]
        )

    labels = ["hil-auto-ko", bench_id.lower()]
    if test.requirement_id:
        labels.append(test.requirement_id)
    if test.equipment_id:
        labels.append(test.equipment_id.lower())

    return JiraTicket(
        issue_key=f"{project_key.upper()}-{issue_number}",
        project_key=project_key.upper(),
        issue_type="Bug",
        summary=f"[{bench_id}] KO {test.name} — {cat_label}",
        priority=priority,  # type: ignore[arg-type]
        labels=labels,
        environment=environment,
        description="\n".join(desc_lines),
        test_name=test.name,
        equipment_id=test.equipment_id,
        requirement_id=test.requirement_id,
    )


def build_jira_tickets_from_run(
    summary: JUnitSummary,
    analyses: list[AIKOAnalysis],
    bench: BenchConfig | None = None,
    project_key: str = "HIL",
) -> list[JiraTicket]:
    """Generate Jira tickets for every FAILED/ERROR test case in a JUnit summary."""
    analyses_by_test = {a.test_name: a for a in analyses}
    tickets: list[JiraTicket] = []
    idx = 101
    for test in summary.tests:
        if test.status in ("FAILED", "ERROR"):
            tickets.append(
                build_jira_ticket_from_ko(
                    test=test,
                    analysis=analyses_by_test.get(test.name),
                    bench=bench,
                    project_key=project_key,
                    issue_number=idx,
                )
            )
            idx += 1
    return tickets


def export_jira_json(tickets: list[JiraTicket]) -> str:
    """Export Jira tickets in Jira REST API bulk create format (issueUpdates)."""
    issue_updates: list[dict[str, Any]] = []
    for t in tickets:
        issue_updates.append(
            {
                "fields": {
                    "project": {"key": t.project_key},
                    "summary": t.summary,
                    "issuetype": {"name": t.issue_type},
                    "priority": {"name": t.priority},
                    "labels": t.labels,
                    "environment": t.environment,
                    "description": t.description,
                }
            }
        )
    return json.dumps({"issueUpdates": issue_updates}, indent=2, ensure_ascii=False)


def export_jira_csv(tickets: list[JiraTicket]) -> str:
    """Export Jira tickets in standard Jira CSV Importer format."""
    buf = io.StringIO()
    writer = csv.writer(buf, quoting=csv.QUOTE_ALL)
    writer.writerow(["Summary", "Issue Type", "Priority", "Labels", "Environment", "Description"])
    for t in tickets:
        writer.writerow(
            [
                t.summary,
                t.issue_type,
                t.priority,
                " ".join(t.labels),
                t.environment,
                t.description,
            ]
        )
    return buf.getvalue()
