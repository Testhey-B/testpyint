"""Jira KO Ticket Generator, Visualizer, and CSV/JSON Exporter panel."""

from typing import Callable
from nicegui import ui

from app.core.ai_analyzer import analyze_failed_tests
from app.core.ci_runner import build_simulated_junit_xml
from app.core.jira_handler import build_jira_tickets_from_run, export_jira_csv, export_jira_json
from app.core.junit_parser import parse_junit_xml
from app.models.schemas import AIKOAnalysis, BenchConfig, JiraTicket, JUnitSummary


class JiraPanelView:
    """UI panel to visualize, simulate, and export Jira Bug tickets for detected KO tests."""

    def __init__(self, get_bench: Callable[[], BenchConfig]) -> None:
        self.get_bench = get_bench
        self.project_key = "HIL"
        self.last_summary: JUnitSummary | None = None
        self.last_analyses: list[AIKOAnalysis] = []
        self.tickets: list[JiraTicket] = []

        self.container: ui.column | None = None
        self.error_banner: ui.row | None = None
        self.error_label: ui.label | None = None

    def build(self) -> None:
        with ui.column().classes("w-full gap-3"):
            with ui.row().classes("w-full items-end justify-between flex-wrap gap-2"):
                with ui.row().classes("items-end gap-2"):
                    ui.input(
                        label="Clé Projet Jira",
                        value=self.project_key,
                        on_change=lambda e: self._on_project_change(e.value),
                    ).classes("w-36").props("dark outlined dense")
                    ui.button(
                        "Simuler KO → Jira",
                        icon="bug_report",
                        on_click=self._simulate_tickets,
                    ).props("color=rose dense").classes("h-10 px-3")

                with ui.row().classes("gap-2 flex-wrap"):
                    ui.button(
                        "Exporter Jira CSV",
                        icon="table_view",
                        on_click=self._download_csv,
                    ).props("outline color=cyan dense").classes("h-10 px-3")
                    ui.button(
                        "Exporter Jira JSON (API)",
                        icon="data_object",
                        on_click=self._download_json,
                    ).props("outline color=amber dense").classes("h-10 px-3")

            with ui.row().classes(
                "w-full items-center gap-2 bg-rose-950/80 border border-rose-800 rounded-xl px-3.5 py-2.5 hidden"
            ) as self.error_banner:
                ui.icon("error_outline", size="sm").classes("text-rose-400 shrink-0")
                self.error_label = ui.label("").classes("text-xs mono-font text-rose-200 flex-1")

            self.container = ui.column().classes("w-full gap-3")
            self._render()

    def update_from_run(self, summary: JUnitSummary, analyses: list[AIKOAnalysis]) -> None:
        self.last_summary = summary
        self.last_analyses = analyses
        bench = self.get_bench()
        self.tickets = build_jira_tickets_from_run(
            summary=summary,
            analyses=analyses,
            bench=bench,
            project_key=self.project_key,
        )
        self._render()

    def _on_project_change(self, value: str) -> None:
        self.project_key = (value or "HIL").strip().upper() or "HIL"
        if self.last_summary:
            self.update_from_run(self.last_summary, self.last_analyses)

    def _simulate_tickets(self) -> None:
        if self.error_banner:
            self.error_banner.classes(add="hidden")
        try:
            bench = self.get_bench()
            junit_xml = build_simulated_junit_xml(bench, "HIL_Jira_Export_Sim")
            summary = parse_junit_xml(junit_xml)
            analyses = analyze_failed_tests(summary.tests, bench=bench)
            self.update_from_run(summary, analyses)
            ui.notify(f"{len(self.tickets)} tickets Jira générés depuis les KO détectés", type="positive")
        except Exception as exc:
            err_msg = f"Erreur génération tickets Jira : {exc}"
            if self.error_label and self.error_banner:
                self.error_label.text = err_msg
                self.error_banner.classes(remove="hidden")
            ui.notify(err_msg, type="negative")

    def _download_csv(self) -> None:
        if not self.tickets:
            ui.notify("Aucun ticket KO à exporter. Lancez ou simulez une campagne d'abord.", type="warning")
            return
        csv_data = export_jira_csv(self.tickets)
        ui.download(csv_data.encode("utf-8"), filename=f"jira_{self.project_key.lower()}_ko_tickets.csv")
        ui.notify("Export Jira CSV téléchargé (importable dans Jira > Issues > Import CSV)", type="positive")

    def _download_json(self) -> None:
        if not self.tickets:
            ui.notify("Aucun ticket KO à exporter. Lancez ou simulez une campagne d'abord.", type="warning")
            return
        json_data = export_jira_json(self.tickets)
        ui.download(json_data.encode("utf-8"), filename=f"jira_{self.project_key.lower()}_ko_tickets.json")
        ui.notify("Export Jira REST JSON (issueUpdates) téléchargé", type="positive")

    def _mark_created(self, ticket: JiraTicket) -> None:
        ticket.status = "Created (Simulated)"
        self._render()
        ui.notify(f"Ticket {ticket.issue_key} validé dans le visualiseur Jira", type="positive")

    def _render(self) -> None:
        if not self.container:
            return
        self.container.clear()

        with self.container:
            if not self.tickets:
                with ui.card().classes("w-full bg-slate-950/90 border border-slate-800 p-6 rounded-xl items-center"):
                    ui.icon("bug_report", size="lg").classes("text-slate-600")
                    ui.label(
                        "Aucun ticket Jira généré. Lancez une campagne CI ou cliquez sur « Simuler KO → Jira »."
                    ).classes("text-sm text-slate-400 text-center")
                return

            # Jira Board Header
            with ui.card().classes("w-full bg-slate-950 border border-sky-900/60 rounded-xl p-0 overflow-hidden"):
                with ui.row().classes(
                    "w-full bg-sky-950/40 border-b border-sky-900/60 px-4 py-2.5 items-center justify-between"
                ):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("view_kanban", size="sm").classes("text-sky-400")
                        ui.label(f"Jira Software • Visualiseur Tickets KO ({self.project_key})").classes(
                            "text-xs font-bold text-sky-200 tracking-wide"
                        )
                    ui.badge(f"{len(self.tickets)} Bugs prêts pour Jira", color="rose").classes("px-2.5 py-0.5 text-xs")

                with ui.column().classes("w-full p-3.5 gap-3"):
                    for ticket in self.tickets:
                        self._render_ticket_card(ticket)

            with ui.expansion("Aperçu Payload Jira REST API (JSON issueUpdates)", icon="data_object").classes(
                "w-full bg-slate-950 border border-slate-800 rounded-xl text-xs"
            ):
                ui.code(export_jira_json(self.tickets), language="json").classes("w-full max-h-72 overflow-auto text-xs")

    def _render_ticket_card(self, ticket: JiraTicket) -> None:
        prio_color = {"Highest": "rose", "High": "amber", "Medium": "sky", "Low": "slate"}.get(ticket.priority, "amber")
        status_color = "emerald" if ticket.status == "Created (Simulated)" else "indigo"

        with ui.card().classes("w-full bg-slate-900/90 border border-slate-800 p-4 rounded-xl gap-2.5"):
            # Top meta row
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("bug_report", size="sm").classes("text-rose-400")
                    ui.badge(ticket.issue_key, color="sky").props("outline").classes("mono-font font-bold")
                    ui.badge(ticket.issue_type, color="rose").classes("text-[11px]")
                    ui.badge(f"Priorité: {ticket.priority}", color=prio_color).props("outline").classes("text-[11px]")
                ui.badge(ticket.status, color=status_color).classes("text-[11px]")

            # Summary
            ui.label(ticket.summary).classes("text-sm font-bold text-slate-100 leading-snug")

            # Labels & Environment
            with ui.row().classes("w-full flex-wrap gap-1.5"):
                for lbl in ticket.labels:
                    ui.badge(lbl, color="slate").props("outline").classes("mono-font text-[10px]")

            with ui.element("div").classes("w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-[11px] mono-font text-cyan-300"):
                ui.label(f"Environnement : {ticket.environment}")

            # Description preview
            with ui.expansion("Description & Stacktrace Jira (Wiki Markup)", icon="article").classes(
                "w-full bg-slate-950/70 border border-slate-800/80 rounded-lg text-xs"
            ):
                ui.code(ticket.description, language="markdown").classes("w-full max-h-60 overflow-auto text-xs")

            # Actions
            with ui.row().classes("w-full justify-end gap-2 pt-1"):
                ui.button(
                    "Copier Description",
                    icon="content_copy",
                    on_click=lambda _, t=ticket: self._copy_ticket(t),
                ).props("outline dense size=sm color=sky").classes("px-3")
                if ticket.status != "Created (Simulated)":
                    ui.button(
                        "Valider Ticket (Simulé)",
                        icon="check",
                        on_click=lambda _, t=ticket: self._mark_created(t),
                    ).props("dense size=sm color=emerald").classes("px-3")

    @staticmethod
    def _copy_ticket(ticket: JiraTicket) -> None:
        full_text = f"{ticket.summary}\n\nEnvironnement: {ticket.environment}\n\n{ticket.description}"
        ui.clipboard.write(full_text)
        ui.notify(f"Ticket {ticket.issue_key} copié dans le presse-papiers", type="positive")
