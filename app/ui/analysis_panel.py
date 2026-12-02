"""JUnit results dashboard and AI KO root-cause analysis cards."""

from nicegui import ui

from app.models.schemas import AIKOAnalysis, JUnitSummary, KOCategory


class AnalysisPanelView:
    """Displays JUnit pass/fail metrics and AI-generated KO diagnostic cards."""

    def __init__(self) -> None:
        self.container: ui.column | None = None

    def build(self) -> None:
        self.container = ui.column().classes("w-full gap-3")
        with self.container:
            ui.label("Lancez une campagne CI pour afficher les résultats JUnit et l'analyse IA des KO.").classes(
                "text-sm text-slate-400 italic py-6 text-center w-full"
            )

    def show_error(self, message: str) -> None:
        if not self.container:
            return
        self.container.clear()
        with self.container:
            with ui.card().classes("w-full bg-rose-950/80 border border-rose-800 p-4 rounded-xl gap-1"):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("error_outline", size="sm").classes("text-rose-400")
                    ui.label("Erreur d'analyse de campagne").classes("text-sm font-bold text-rose-200")
                ui.label(message).classes("text-xs mono-font text-rose-100")

    def update_results(self, summary: JUnitSummary, analyses: list[AIKOAnalysis]) -> None:
        if not self.container:
            return
        self.container.clear()

        with self.container:
            # KPI row
            with ui.row().classes("w-full gap-3"):
                self._kpi_card("Total Tests", str(summary.total), "text-slate-100")
                self._kpi_card("PASSED", str(summary.passed), "text-emerald-400")
                self._kpi_card("FAILED (KO)", str(summary.failed + summary.errors), "text-rose-400")
                self._kpi_card("Durée", f"{summary.duration_s:.2f}s", "text-cyan-400")

            pass_ratio = (summary.passed / summary.total) if summary.total else 0.0
            ui.linear_progress(value=pass_ratio, show_value=False).props("color=emerald track-color=rose rounded").classes("w-full")

            # AI KO cards
            ui.label(f"Diagnostic IA des KO ({len(analyses)})").classes(
                "text-xs font-semibold uppercase tracking-wider text-slate-400 mt-2"
            )
            if not analyses:
                ui.label("Aucun KO détecté sur cette campagne.").classes("text-sm text-emerald-400")
            else:
                for item in analyses:
                    self._render_ai_card(item)

            # Full test list
            ui.label("Détail des cas de test (JUnit XML)").classes(
                "text-xs font-semibold uppercase tracking-wider text-slate-400 mt-2"
            )
            with ui.column().classes("w-full gap-1.5"):
                for tc in summary.tests:
                    color = "text-emerald-400" if tc.status == "PASSED" else "text-rose-400"
                    with ui.row().classes(
                        "w-full items-center justify-between bg-slate-950 border border-slate-800 rounded-lg px-3 py-2"
                    ):
                        with ui.column().classes("gap-0"):
                            ui.label(tc.name).classes("text-xs mono-font text-slate-200")
                            ui.label(f"Req: {tc.requirement_id or 'N/A'} | Équipement: {tc.equipment_id or 'N/A'}").classes(
                                "text-[11px] text-slate-400 mono-font"
                            )
                        ui.label(tc.status).classes(f"text-xs font-bold mono-font {color}")

    @staticmethod
    def _kpi_card(title: str, value: str, value_cls: str) -> None:
        with ui.card().classes("flex-1 bg-slate-950/90 border border-slate-800 p-4 rounded-xl"):
            ui.label(title).classes("text-xs text-slate-400 font-medium uppercase tracking-wide")
            ui.label(value).classes(f"text-2xl font-bold mono-font mt-1 {value_cls}")

    @staticmethod
    def _render_ai_card(item: AIKOAnalysis) -> None:
        cat_color = {
            KOCategory.HARDWARE_FAILURE: "amber",
            KOCategory.NETWORK_TIMEOUT: "orange",
            KOCategory.CONFIG_ISSUE: "indigo",
            KOCategory.SOFTWARE_BUG: "rose",
        }.get(item.category, "rose")

        with ui.card().classes("w-full bg-slate-950/90 border border-rose-900/60 p-4 rounded-xl gap-3 shadow-md"):
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                ui.label(item.test_name).classes("text-sm font-bold mono-font text-rose-300")
                with ui.row().classes("items-center gap-2"):
                    ui.badge(item.category.value, color=cat_color).classes("px-2.5 py-0.5 text-xs")
                    ui.badge(f"Source: {item.source.upper()}", color="slate").props("outline").classes("text-xs")

            with ui.column().classes("w-full gap-2 text-xs"):
                with ui.element("div").classes("w-full bg-rose-950/30 border border-rose-900/40 rounded-lg p-3"):
                    ui.label("Cause racine probable").classes("text-rose-300 font-semibold mb-1")
                    ui.label(item.root_cause).classes("text-slate-200 leading-relaxed")
                with ui.element("div").classes("w-full bg-emerald-950/30 border border-emerald-900/40 rounded-lg p-3"):
                    ui.label("Action corrective recommandée").classes("text-emerald-300 font-semibold mb-1")
                    ui.label(item.corrective_action).classes("text-emerald-100 leading-relaxed")
