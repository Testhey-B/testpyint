"""Siemens Polarion ReqIF import, coverage matrix, enriched ReqIF export, and Polarion LiveDoc Simulator."""

from datetime import datetime, timezone
from typing import Callable
from nicegui import events, ui

from app.core.ai_analyzer import analyze_failed_tests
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
from app.models.schemas import AIKOAnalysis, BenchConfig, CoverageReport, JUnitSummary, ReqIFDocAsCode, ReqIFHeaderMeta, ReqIFRequirement


class PolarionPanelView:
    """UI panel for ReqIF traceability, coverage calculation, and simulated Polarion LiveDoc viewer."""

    def __init__(
        self,
        default_reqif_xml: str = "",
        get_bench: Callable[[], BenchConfig] | None = None,
    ) -> None:
        self.raw_reqif_xml: str = default_reqif_xml
        self.loaded_doc_json: str = ""
        self.doc_meta: ReqIFHeaderMeta = ReqIFHeaderMeta(
            title="Spécifications Système HIL VCU-Gen4",
            repository_id="HIL_ECU_VALIDATION",
        )
        self.get_bench = get_bench
        self.requirements: list[ReqIFRequirement] = parse_reqif(default_reqif_xml) if default_reqif_xml else []
        self.last_summary: JUnitSummary | None = None
        self.last_analyses: list[AIKOAnalysis] = []
        self.coverage: CoverageReport | None = None

        # Simulated Polarion ALM state
        self.polarion_revision: int = 1
        self.polarion_synced_at: str | None = None
        self.polarion_synced_reqs: list[ReqIFRequirement] = list(self.requirements)

        self.metrics_row: ui.row | None = None
        self.error_banner: ui.row | None = None
        self.error_label: ui.label | None = None
        self.polarion_viewer_container: ui.column | None = None

    def build(self) -> None:
        with ui.column().classes("w-full gap-3"):
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                ui.upload(
                    label="Importer .reqif ou .json",
                    auto_upload=True,
                    on_upload=self._handle_upload,
                ).props("accept=.reqif,.xml,.json dark flat bordered").classes("max-w-xs")

                with ui.row().classes("gap-2 flex-wrap"):
                    ui.button(
                        "Simuler Campagne & Sync",
                        icon="play_circle",
                        on_click=self._simulate_and_sync,
                    ).props("color=sky dense")
                    ui.button(
                        "Sync API Polarion",
                        icon="cloud_upload",
                        on_click=self._sync_polarion,
                    ).props("color=indigo dense")
                    ui.button(
                        "Télécharger ReqIF enrichi",
                        icon="download",
                        on_click=self._download_enriched_reqif,
                    ).props("outline color=cyan dense")
                    ui.button(
                        "Doc-as-Code JSON",
                        icon="data_object",
                        on_click=self._download_doc_json,
                    ).props("outline color=amber dense")
                    ui.button(
                        "Doc-as-Code MD",
                        icon="description",
                        on_click=self._download_doc_markdown,
                    ).props("outline color=emerald dense")

            with ui.row().classes(
                "w-full items-center gap-2 bg-rose-950/80 border border-rose-800 rounded-xl px-3.5 py-2.5 hidden"
            ) as self.error_banner:
                ui.icon("error_outline", size="sm").classes("text-rose-400 shrink-0")
                self.error_label = ui.label("").classes("text-xs mono-font text-rose-200 flex-1")

            self.metrics_row = ui.row().classes("w-full gap-3")
            self.polarion_viewer_container = ui.column().classes("w-full gap-2")
            self._render()

    def _show_error(self, message: str) -> None:
        if self.error_label and self.error_banner:
            self.error_label.text = message
            self.error_banner.classes(remove="hidden")

    def _clear_error(self) -> None:
        if self.error_banner:
            self.error_banner.classes(add="hidden")

    def update_from_run(self, summary: JUnitSummary, analyses: list[AIKOAnalysis]) -> None:
        self.last_summary = summary
        self.last_analyses = analyses
        if self.requirements:
            self.coverage = compute_coverage(self.requirements, summary, analyses)
        self._render()

    def _simulate_and_sync(self) -> None:
        """One-click simulation: runs simulated JUnit + AI KO analysis and syncs into Polarion LiveDoc."""
        self._clear_error()
        if not self.requirements:
            msg = "Aucune exigence ReqIF chargée."
            self._show_error(msg)
            ui.notify(msg, type="warning")
            return
        try:
            if self.get_bench:
                bench = self.get_bench()
                junit_xml = build_simulated_junit_xml(bench, "HIL_Polarion_Sim")
                summary = parse_junit_xml(junit_xml)
                analyses = analyze_failed_tests(summary.tests, bench=bench)
                self.last_summary = summary
                self.last_analyses = analyses
                self.coverage = compute_coverage(self.requirements, summary, analyses)
            self._sync_polarion()
        except Exception as exc:
            err_msg = f"Erreur lors de la simulation Polarion : {exc}"
            self._show_error(err_msg)
            ui.notify(err_msg, type="negative")

    def _handle_upload(self, e: events.UploadEventArguments) -> None:
        self._clear_error()
        try:
            content = e.content.read().decode("utf-8")
            filename = (e.name or "").lower()
            if filename.endswith(".json") or content.lstrip().startswith("{"):
                doc = parse_doc_as_code_json(content)
                self.raw_reqif_xml = ""
                self.loaded_doc_json = doc.model_dump_json(indent=2)
                self.doc_meta = doc.document
                self.requirements = list(doc.requirements)

                total = len(doc.requirements)
                passed = sum(1 for r in doc.requirements if r.verification_status == "Passed")
                failed = sum(1 for r in doc.requirements if r.verification_status == "Failed")
                not_run = sum(1 for r in doc.requirements if r.verification_status == "Not Run")
                covered = passed + failed
                self.coverage = CoverageReport(
                    total_requirements=total,
                    covered_requirements=covered,
                    passed_requirements=passed,
                    failed_requirements=failed,
                    not_run_requirements=not_run,
                    coverage_rate_pct=round((covered / total) * 100.0, 2) if total else 0.0,
                    pass_rate_pct=round((passed / covered) * 100.0, 2) if covered else 0.0,
                    requirements=list(doc.requirements),
                )
                self.polarion_synced_reqs = list(doc.requirements)
                self.polarion_synced_at = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
                self._render()
                ui.notify(f"{total} exigences chargées depuis le JSON {e.name}", type="positive")
                return

            reqs = parse_reqif(content)
            self.raw_reqif_xml = content
            self.loaded_doc_json = ""
            self.requirements = reqs
            if self.last_summary:
                self.coverage = compute_coverage(self.requirements, self.last_summary, self.last_analyses)
            else:
                self.coverage = None
                self.polarion_synced_reqs = list(reqs)
            self._render()
            ui.notify(f"{len(reqs)} exigences importées depuis {e.name}", type="positive")
        except Exception as exc:
            err_msg = f"Erreur import ReqIF/JSON : {exc}"
            self._show_error(err_msg)
            ui.notify(err_msg, type="negative")

    def _download_enriched_reqif(self) -> None:
        if not self.raw_reqif_xml or not self.coverage:
            ui.notify("Simulez ou exécutez une campagne avant d'exporter le ReqIF.", type="warning")
            return
        enriched = export_enriched_reqif(self.raw_reqif_xml, self.coverage)
        ui.download(enriched.encode("utf-8"), filename="polarion_enriched_results.reqif")
        ui.notify("Export ReqIF enrichi généré", type="positive")

    def _download_doc_json(self) -> None:
        if not self.raw_reqif_xml and not self.loaded_doc_json:
            ui.notify("Importez un fichier ReqIF ou JSON d'abord.", type="warning")
            return
        doc_json = (
            export_doc_as_code_json(self.raw_reqif_xml, coverage=self.coverage)
            if self.raw_reqif_xml
            else self.loaded_doc_json
        )
        ui.download(doc_json.encode("utf-8"), filename="reqif_doc_as_code.json")
        ui.notify("Export Doc-as-Code JSON généré", type="positive")

    def _download_doc_markdown(self) -> None:
        if not self.raw_reqif_xml:
            ui.notify("Importez un fichier ReqIF d'abord.", type="warning")
            return
        doc_md = export_doc_as_code_markdown(self.raw_reqif_xml, coverage=self.coverage)
        ui.download(doc_md.encode("utf-8"), filename="TRACEABILITY_SPEC.md")
        ui.notify("Export Doc-as-Code Markdown généré", type="positive")

    def _sync_polarion(self) -> None:
        if not self.coverage:
            ui.notify("Aucune matrice de couverture calculée. Cliquez sur 'Simuler Campagne & Sync'.", type="warning")
            return
        self.polarion_revision += 1
        self.polarion_synced_at = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
        self.polarion_synced_reqs = list(self.coverage.requirements)
        self._render()
        ui.notify(
            f"Polarion Simulateur synchronisé (Rev. #{self.polarion_revision}) : "
            f"{self.coverage.covered_requirements}/{self.coverage.total_requirements} exigences mises à jour.",
            type="positive",
        )

    def _render(self) -> None:
        if not self.metrics_row or not self.polarion_viewer_container:
            return
        self.metrics_row.clear()
        self.polarion_viewer_container.clear()

        reqs = self.coverage.requirements if self.coverage else self.requirements
        cov_pct = f"{self.coverage.coverage_rate_pct:.1f}%" if self.coverage else "0.0%"
        pass_pct = f"{self.coverage.pass_rate_pct:.1f}%" if self.coverage else "0.0%"

        with self.metrics_row:
            self._metric("Exigences ReqIF", str(len(reqs)), "text-slate-100")
            self._metric("Taux de Couverture", cov_pct, "text-cyan-400")
            self._metric("Taux de Réussite", pass_pct, "text-emerald-400")

        # Simulated Polarion ALM LiveDoc Container
        with self.polarion_viewer_container:
            with ui.card().classes("w-full bg-slate-950 border border-indigo-900/60 rounded-xl p-0 overflow-hidden"):
                # Polarion Top Bar
                with ui.row().classes(
                    "w-full bg-indigo-950/50 border-b border-indigo-900/60 px-4 py-2.5 items-center justify-between"
                ):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("hub", size="sm").classes("text-indigo-400")
                        ui.label("Siemens Polarion ALM • Simulateur LiveDoc").classes(
                            "text-xs font-bold text-indigo-200 tracking-wide"
                        )
                        ui.badge(self.doc_meta.repository_id or "HIL_ECU_VALIDATION", color="indigo").props("outline")
                    with ui.row().classes("items-center gap-2"):
                        sync_txt = (
                            f"Rev. #{self.polarion_revision} • Sync {self.polarion_synced_at}"
                            if self.polarion_synced_at
                            else f"Rev. #{self.polarion_revision} • Hors ligne (Prêt)"
                        )
                        ui.label(sync_txt).classes("text-[11px] mono-font text-slate-300")

                # LiveDoc Body
                with ui.column().classes("w-full p-3 gap-2.5"):
                    doc_title = self.doc_meta.title or "Spécifications Système HIL VCU-Gen4"
                    ui.label(f"Document : {doc_title} (Work Items)").classes(
                        "text-xs font-semibold text-slate-300 px-1"
                    )

                    display_reqs = self.polarion_synced_reqs if self.polarion_synced_at else reqs
                    for req in display_reqs:
                        self._render_polarion_work_item(req)

            if self.raw_reqif_xml or self.loaded_doc_json:
                with ui.expansion("Doc-as-Code : Aperçu Parsing ReqIF → JSON", icon="data_object").classes(
                    "w-full bg-slate-950 border border-slate-800 rounded-xl text-xs"
                ):
                    doc_json = (
                        export_doc_as_code_json(self.raw_reqif_xml, coverage=self.coverage)
                        if self.raw_reqif_xml
                        else self.loaded_doc_json
                    )
                    ui.code(doc_json, language="json").classes("w-full max-h-72 overflow-auto text-xs")

    @staticmethod
    def _render_polarion_work_item(req: ReqIFRequirement) -> None:
        status_cfg = {
            "Passed": ("emerald", "check_circle", "border-emerald-900/60"),
            "Failed": ("rose", "error", "border-rose-900/70"),
            "Not Run": ("slate", "radio_button_unchecked", "border-slate-800"),
        }
        badge_color, icon_name, border_cls = status_cfg.get(
            req.verification_status, ("slate", "help", "border-slate-800")
        )

        with ui.card().classes(f"w-full bg-slate-900/80 border {border_cls} p-3 rounded-lg gap-1.5"):
            with ui.row().classes("w-full items-center justify-between gap-2"):
                with ui.row().classes("items-center gap-2"):
                    ui.icon(icon_name, size="xs").classes(f"text-{badge_color}-400")
                    ui.badge(req.req_id, color="sky").props("outline")
                    ui.label(req.title).classes("text-xs font-semibold text-slate-100")
                ui.badge(req.verification_status, color=badge_color)

            ui.label(req.description).classes("text-[11px] text-slate-400 leading-snug")

            if req.linked_tests:
                with ui.row().classes("w-full items-center gap-1.5 flex-wrap pt-1"):
                    ui.label("verifies ←").classes("text-[10px] mono-font text-indigo-400")
                    for test_name in req.linked_tests:
                        ui.badge(test_name, color="slate").props("outline").classes("mono-font text-[10px]")

            if req.verification_comment:
                comment_cls = (
                    "text-amber-300 bg-rose-950/40 border-rose-900/50"
                    if req.verification_status == "Failed"
                    else "text-emerald-300 bg-emerald-950/30 border-emerald-900/40"
                )
                with ui.element("div").classes(f"w-full border rounded px-2.5 py-1.5 mt-1 text-[11px] mono-font {comment_cls}"):
                    ui.label(req.verification_comment)

    @staticmethod
    def _metric(label: str, val: str, cls: str) -> None:
        with ui.card().classes("flex-1 bg-slate-950/90 border border-slate-800 p-4 rounded-xl"):
            ui.label(label).classes("text-xs text-slate-400 font-medium uppercase tracking-wide")
            ui.label(val).classes(f"text-2xl font-bold mono-font mt-1 {cls}")
