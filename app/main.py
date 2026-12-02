"""Main application entrypoint: FastAPI REST endpoints + NiceGUI Dark Mode Engineering workspace."""

import json
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from nicegui import app, ui
from pydantic import BaseModel

from app.config import get_settings
from app.core.ai_analyzer import analyze_failed_tests
from app.core.ci_generator import generate_pipeline
from app.core.ci_runner import fetch_github_runs, run_ci_pipeline
from app.core.jira_handler import build_jira_tickets_from_run, export_jira_csv, export_jira_json
from app.core.junit_parser import parse_junit_xml
from app.core.reqif_handler import compute_coverage, export_enriched_reqif, parse_reqif, reqif_to_doc_as_code
from app.core.yaml_parser import BenchYAMLParseError, parse_bench_yaml
from app.models.database import BenchRecord, TestRunRecord, get_session, init_db
from app.models.schemas import (
    BenchConfig,
    CIEngine,
    CIGeneratedPipeline,
    CIGenerateRequest,
    CIRunResponse,
    CoverageReport,
    ReqIFDocAsCode,
)
from app.ui.analysis_panel import AnalysisPanelView
from app.ui.bench_twin import BenchTwinView
from app.ui.ci_panel import CIPanelView
from app.ui.jira_panel import JiraPanelView
from app.ui.polarion_panel import PolarionPanelView
from app.ui.theme import apply_engineering_theme

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


class YAMLPayload(BaseModel):
    yaml_content: str


class PolarionSyncRequest(BaseModel):
    reqif_xml: str
    junit_xml: str
    bench_yaml: str | None = None


class ReqIFToJsonRequest(BaseModel):
    reqif_xml: str
    junit_xml: str | None = None


class JiraExportRequest(BaseModel):
    junit_xml: str
    bench_yaml: str | None = None
    project_key: str = "HIL"
    export_format: str = "json"


def _load_default_bench_yaml() -> str:
    sample_path = SAMPLES_DIR / "paillasse_hil_01.yaml"
    if sample_path.exists():
        return sample_path.read_text(encoding="utf-8")
    return (
        "bench_id: HIL-BENCH-01\n"
        "name: Paillasse HIL Default\n"
        "location: Labo A\n"
        "status: online\n"
        "grid:\n  cols: 4\n  rows: 3\n"
        "equipments: []\n"
    )


def _load_default_reqif() -> str:
    sample_path = SAMPLES_DIR / "sample_polarion_export.reqif"
    if sample_path.exists():
        return sample_path.read_text(encoding="utf-8")
    return ""


def _seed_default_bench() -> None:
    init_db()
    default_yaml = _load_default_bench_yaml()
    bench = parse_bench_yaml(default_yaml)
    with get_session() as session:
        existing = session.query(BenchRecord).filter_by(bench_id=bench.bench_id).first()
        if not existing:
            session.add(
                BenchRecord(
                    bench_id=bench.bench_id,
                    name=bench.name,
                    location=bench.location,
                    yaml_content=default_yaml,
                )
            )
            session.commit()


def register_api_routes(fastapi_app: FastAPI) -> None:
    """Register REST API endpoints on the FastAPI instance."""

    @fastapi_app.get("/api/health")
    def healthcheck() -> dict[str, str]:
        return {"status": "ok", "service": get_settings().app_name}

    @fastapi_app.get("/api/benches", response_model=list[dict])
    def list_benches() -> list[dict]:
        with get_session() as session:
            rows = session.query(BenchRecord).all()
            return [
                {"bench_id": r.bench_id, "name": r.name, "location": r.location}
                for r in rows
            ]

    @fastapi_app.post("/api/benches/validate", response_model=BenchConfig)
    def validate_bench_yaml(payload: YAMLPayload) -> BenchConfig:
        try:
            return parse_bench_yaml(payload.yaml_content)
        except BenchYAMLParseError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @fastapi_app.post("/api/benches/save", response_model=BenchConfig)
    def save_bench_yaml(payload: YAMLPayload) -> BenchConfig:
        try:
            bench = parse_bench_yaml(payload.yaml_content)
        except BenchYAMLParseError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        with get_session() as session:
            record = session.query(BenchRecord).filter_by(bench_id=bench.bench_id).first()
            if record:
                record.name = bench.name
                record.location = bench.location
                record.yaml_content = payload.yaml_content
            else:
                session.add(
                    BenchRecord(
                        bench_id=bench.bench_id,
                        name=bench.name,
                        location=bench.location,
                        yaml_content=payload.yaml_content,
                    )
                )
            session.commit()
        return bench

    @fastapi_app.post("/api/ci/generate", response_model=CIGeneratedPipeline)
    def api_generate_ci(req: CIGenerateRequest) -> CIGeneratedPipeline:
        with get_session() as session:
            record = session.query(BenchRecord).filter_by(bench_id=req.bench_id).first()
        if record:
            bench = parse_bench_yaml(record.yaml_content)
        else:
            bench = parse_bench_yaml(_load_default_bench_yaml())
        return generate_pipeline(
            bench=bench,
            engine=req.engine,
            campaign_name=req.campaign_name,
            runner_tags=req.runner_tags,
        )

    @fastapi_app.post("/api/ci/run", response_model=CIRunResponse)
    async def api_run_ci(req: CIGenerateRequest) -> CIRunResponse:
        with get_session() as session:
            record = session.query(BenchRecord).filter_by(bench_id=req.bench_id).first()
        bench = parse_bench_yaml(record.yaml_content) if record else parse_bench_yaml(_load_default_bench_yaml())
        result = await run_ci_pipeline(
            bench=bench,
            campaign_name=req.campaign_name,
            engine=req.engine,
            step_delay_s=0.0,
        )
        analyses = analyze_failed_tests(result.summary.tests, bench=bench)
        with get_session() as session:
            session.add(
                TestRunRecord(
                    run_id=result.run_id,
                    bench_id=result.bench_id,
                    campaign_name=result.campaign_name,
                    engine=result.engine.value,
                    status=result.status,
                    total_tests=result.summary.total,
                    passed_tests=result.summary.passed,
                    failed_tests=result.summary.failed,
                    junit_xml=result.junit_xml,
                    logs=result.logs,
                    ai_analyses_json=json.dumps([a.model_dump(mode="json") for a in analyses]),
                )
            )
            session.commit()
        return result

    @fastapi_app.post("/api/polarion/coverage", response_model=CoverageReport)
    def api_polarion_coverage(payload: PolarionSyncRequest) -> CoverageReport:
        try:
            reqs = parse_reqif(payload.reqif_xml)
            summary = parse_junit_xml(payload.junit_xml)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        bench = parse_bench_yaml(payload.bench_yaml) if payload.bench_yaml else None
        analyses = analyze_failed_tests(summary.tests, bench=bench)
        return compute_coverage(reqs, summary, analyses)

    @fastapi_app.post("/api/polarion/sync")
    def api_polarion_sync(payload: PolarionSyncRequest) -> Response:
        try:
            reqs = parse_reqif(payload.reqif_xml)
            summary = parse_junit_xml(payload.junit_xml)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        bench = parse_bench_yaml(payload.bench_yaml) if payload.bench_yaml else None
        analyses = analyze_failed_tests(summary.tests, bench=bench)
        coverage = compute_coverage(reqs, summary, analyses)
        enriched_xml = export_enriched_reqif(payload.reqif_xml, coverage)
        return Response(content=enriched_xml, media_type="application/xml")

    @fastapi_app.post("/api/polarion/reqif-to-json", response_model=ReqIFDocAsCode)
    def api_reqif_to_json(payload: ReqIFToJsonRequest) -> ReqIFDocAsCode:
        try:
            reqs = parse_reqif(payload.reqif_xml)
            coverage = None
            if payload.junit_xml:
                summary = parse_junit_xml(payload.junit_xml)
                coverage = compute_coverage(reqs, summary)
            return reqif_to_doc_as_code(payload.reqif_xml, coverage=coverage)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @fastapi_app.get("/api/github/runs")
    async def api_github_runs(owner: str | None = None, repo: str | None = None) -> list[dict]:
        cfg = get_settings()
        target_owner = owner or cfg.github_owner
        target_repo = repo or cfg.github_repo
        if not cfg.github_token or not target_owner or not target_repo:
            raise HTTPException(
                status_code=400,
                detail="Configurez GITHUB_TOKEN, GITHUB_OWNER et GITHUB_REPO dans .env.",
            )
        return await fetch_github_runs(owner=target_owner, repo=target_repo, token=cfg.github_token)

    @fastapi_app.post("/api/jira/export")
    def api_jira_export(payload: JiraExportRequest) -> Response:
        try:
            summary = parse_junit_xml(payload.junit_xml)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        bench = parse_bench_yaml(payload.bench_yaml) if payload.bench_yaml else None
        analyses = analyze_failed_tests(summary.tests, bench=bench)
        tickets = build_jira_tickets_from_run(
            summary=summary,
            analyses=analyses,
            bench=bench,
            project_key=payload.project_key,
        )
        if payload.export_format.lower() == "csv":
            return Response(content=export_jira_csv(tickets), media_type="text/csv")
        return Response(content=export_jira_json(tickets), media_type="application/json")


register_api_routes(app)


@ui.page("/")
def main_page() -> None:
    """Render the split-screen Dark Mode Engineering workspace."""
    apply_engineering_theme()
    _seed_default_bench()

    initial_yaml = _load_default_bench_yaml()
    default_reqif = _load_default_reqif()

    def _save_bench_to_db(bench: BenchConfig, yaml_txt: str) -> None:
        with get_session() as session:
            rec = session.query(BenchRecord).filter_by(bench_id=bench.bench_id).first()
            if rec:
                rec.name = bench.name
                rec.location = bench.location
                rec.yaml_content = yaml_txt
                session.commit()

    twin_view = BenchTwinView(initial_yaml=initial_yaml, on_bench_updated=_save_bench_to_db)
    twin_view.build_drawer()

    analysis_view = AnalysisPanelView()
    polarion_view = PolarionPanelView(
        default_reqif_xml=default_reqif,
        get_bench=lambda: twin_view.bench,
    )
    jira_view = JiraPanelView(get_bench=lambda: twin_view.bench)

    async def _on_ci_completed(run_res: CIRunResponse) -> None:
        try:
            analyses = analyze_failed_tests(run_res.summary.tests, bench=twin_view.bench)
            analysis_view.update_results(run_res.summary, analyses)
            polarion_view.update_from_run(run_res.summary, analyses)
            jira_view.update_from_run(run_res.summary, analyses)
        except Exception as exc:
            analysis_view.show_error(f"Erreur lors du post-traitement des résultats : {exc}")
            raise

    ci_view = CIPanelView(get_bench=lambda: twin_view.bench, on_run_completed=_on_ci_completed)

    # Top Header
    with ui.header().classes(
        "bg-slate-950/95 backdrop-blur border-b border-slate-800/90 px-6 py-3.5 items-center justify-between"
    ):
        with ui.row().classes("items-center gap-3.5"):
            with ui.element("div").classes(
                "w-10 h-10 rounded-xl bg-sky-500/10 border border-sky-500/30 flex items-center justify-center"
            ):
                ui.icon("precision_manufacturing", size="sm").classes("text-sky-400")
            with ui.column().classes("gap-0"):
                ui.label("HIL-Twin & Polarion ALM").classes("text-lg font-bold text-slate-100 tracking-tight")
                ui.label("Jumeau Numérique Paillasse • CI-as-Code • Analyse IA • ReqIF").classes(
                    "text-xs text-slate-400"
                )
        with ui.row().classes("items-center gap-2.5"):
            settings = get_settings()
            ui.badge(
                "LLM: API Connectée" if settings.has_llm else "LLM: Heuristique POC",
                color="emerald" if settings.has_llm else "sky",
            ).props("outline").classes("px-3 py-1 text-xs font-medium")
            ui.badge("Dark Engineering UI", color="slate").props("outline").classes("px-3 py-1 text-xs")

    # Split-Screen Workspace
    with ui.row().classes("w-full max-w-[1720px] mx-auto p-5 gap-5 items-start no-wrap flex-col lg:flex-row"):
        # Left Pane: Interactive 2D Digital Twin
        with ui.column().classes("w-full lg:w-[54%] gap-4"):
            twin_view.build_visual_pane()

        # Right Pane: Tabbed YAML / CI / AI Analysis / Polarion ReqIF / Jira
        with ui.card().classes("w-full lg:w-[46%] bg-slate-900/90 border border-slate-800/90 p-5 rounded-2xl shadow-xl"):
            with ui.tabs().props("indicator-color=sky active-color=sky inline-label").classes(
                "w-full text-slate-300 border-b border-slate-800"
            ) as tabs:
                tab_yaml = ui.tab("Éditeur YAML", icon="code")
                tab_ci = ui.tab("CI-as-Code", icon="rocket_launch")
                tab_ai = ui.tab("Analyse IA & KO", icon="psychology")
                tab_reqif = ui.tab("Polarion ReqIF", icon="fact_check")
                tab_jira = ui.tab("Tickets Jira", icon="bug_report")

            with ui.tab_panels(tabs, value=tab_yaml).classes("w-full bg-transparent pt-4"):
                with ui.tab_panel(tab_yaml).classes("p-0"):
                    twin_view.build_yaml_pane()
                with ui.tab_panel(tab_ci).classes("p-0"):
                    ci_view.build()
                with ui.tab_panel(tab_ai).classes("p-0"):
                    analysis_view.build()
                with ui.tab_panel(tab_reqif).classes("p-0"):
                    polarion_view.build()
                with ui.tab_panel(tab_jira).classes("p-0"):
                    jira_view.build()


if __name__ in {"__main__", "__mp_main__"}:
    settings = get_settings()
    _seed_default_bench()
    ui.run(
        host=settings.app_host,
        port=settings.app_port,
        title=settings.app_name,
        reload=False,
    )
