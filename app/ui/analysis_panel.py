"""JUnit results dashboard and AI KO root-cause analysis cards."""

from nicegui import ui

from app.models.schemas import AIKOAnalysis, JUnitSummary, KOCategory


class AnalysisPanelView:
    """Displays JUnit pass/fail metrics, AI KO diagnostics, and a filterable test table."""

    def __init__(self) -> None:
        self.container: ui.column | None = None
        self._status_filter: str = "ALL"
        self._search_query: str = ""
        self._all_rows: list[dict[str, str]] = []
        self._table: ui.table | None = None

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
        self._status_filter = "ALL"
        self._search_query = ""

        ko_count = summary.failed + summary.errors
        pass_ratio = (summary.passed / summary.total) if summary.total else 0.0
        pass_pct = pass_ratio * 100.0

        # Sort KO first, then PASSED, preserving test name order within each group
        sorted_tests = sorted(
            summary.tests,
            key=lambda t: (0 if t.status != "PASSED" else 1, t.name),
        )
        self._all_rows = [
            {
                "status": tc.status,
                "name": tc.name,
                "requirement_id": tc.requirement_id or "N/A",
                "equipment_id": tc.equipment_id or "N/A",
                "duration": f"{tc.time_s:.2f}s",
            }
            for tc in sorted_tests
        ]

        with self.container:
            # KPI row
            with ui.row().classes("w-full gap-3 flex-wrap"):
                self._kpi_card("Total Tests", str(summary.total), "text-slate-100")
                self._kpi_card("PASSED", f"{summary.passed} ({pass_pct:.1f}%)", "text-emerald-400")
                self._kpi_card("FAILED (KO)", str(ko_count), "text-rose-400")
                self._kpi_card("Durée totale", f"{summary.duration_s:.2f}s", "text-cyan-400")

            with ui.column().classes("w-full gap-1"):
                with ui.row().classes("w-full justify-between text-xs text-slate-400 mono-font"):
                    ui.label(f"Taux de réussite : {summary.passed}/{summary.total} ({pass_pct:.1f}%)")
                    ui.label(f"{ko_count} KO à traiter" if ko_count else "Aucun KO").classes(
                        "text-rose-400 font-semibold" if ko_count else "text-emerald-400 font-semibold"
                    )
                ui.linear_progress(value=pass_ratio, show_value=False).props(
                    "color=emerald track-color=rose rounded size=10px"
                ).classes("w-full")

            # AI KO cards (accordion so 5+ KOs stay compact and scannable)
            ui.label(f"Diagnostic IA des KO ({len(analyses)})").classes(
                "text-xs font-semibold uppercase tracking-wider text-slate-400 mt-2"
            )
            if not analyses:
                ui.label("Aucun KO détecté sur cette campagne.").classes("text-sm text-emerald-400")
            else:
                with ui.column().classes("w-full gap-2"):
                    for idx, item in enumerate(analyses):
                        self._render_ai_card(item, expanded=(idx == 0))

            # Filterable, paginated test table
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 mt-3"):
                ui.label(f"Détail des cas de test JUnit ({summary.total})").classes(
                    "text-xs font-semibold uppercase tracking-wider text-slate-400"
                )
                with ui.row().classes("items-center gap-2 flex-wrap"):
                    ui.toggle(
                        options={
                            "ALL": f"Tous ({summary.total})",
                            "FAILED": f"KO ({ko_count})",
                            "PASSED": f"PASSED ({summary.passed})",
                        },
                        value="ALL",
                        on_change=lambda e: self._on_filter_change(status=e.value),
                    ).props("dark dense no-caps toggle-color=cyan color=slate-900")
                    ui.input(
                        placeholder="Rechercher test, REQ, équipement...",
                        on_change=lambda e: self._on_filter_change(query=e.value or ""),
                    ).props("dark outlined dense clearable").classes("w-64")

            columns = [
                {"name": "status", "label": "Statut", "field": "status", "align": "left", "sortable": True},
                {"name": "name", "label": "Cas de test", "field": "name", "align": "left", "sortable": True},
                {"name": "requirement_id", "label": "Exigence", "field": "requirement_id", "align": "left", "sortable": True},
                {"name": "equipment_id", "label": "Équipement", "field": "equipment_id", "align": "left", "sortable": True},
                {"name": "duration", "label": "Durée", "field": "duration", "align": "right", "sortable": True},
            ]
            self._table = ui.table(
                columns=columns,
                rows=self._filtered_rows(),
                row_key="name",
                pagination={"rowsPerPage": 10, "sortBy": "status"},
            ).props("dark flat bordered dense").classes("w-full bg-slate-950 border-slate-800 rounded-xl mono-font text-xs")

            self._table.add_slot(
                "body-cell-status",
                """
                <q-td :props="props">
                    <q-badge
                        :color="props.value === 'PASSED' ? 'positive' : 'negative'"
                        :label="props.value"
                        class="text-xs font-bold px-2 py-0.5"
                    />
                </q-td>
                """,
            )

    def _on_filter_change(self, *, status: str | None = None, query: str | None = None) -> None:
        if status is not None:
            self._status_filter = status
        if query is not None:
            self._search_query = query.strip().lower()
        if self._table is not None:
            self._table.rows = self._filtered_rows()
            self._table.update()

    def _filtered_rows(self) -> list[dict[str, str]]:
        rows = self._all_rows
        if self._status_filter == "FAILED":
            rows = [r for r in rows if r["status"] != "PASSED"]
        elif self._status_filter == "PASSED":
            rows = [r for r in rows if r["status"] == "PASSED"]

        if self._search_query:
            q = self._search_query
            rows = [
                r
                for r in rows
                if q in r["name"].lower()
                or q in r["requirement_id"].lower()
                or q in r["equipment_id"].lower()
            ]
        return rows

    @staticmethod
    def _kpi_card(title: str, value: str, value_cls: str) -> None:
        with ui.card().classes("flex-1 min-w-[140px] bg-slate-950/90 border border-slate-800 p-4 rounded-xl"):
            ui.label(title).classes("text-xs text-slate-400 font-medium uppercase tracking-wide")
            ui.label(value).classes(f"text-2xl font-bold mono-font mt-1 {value_cls}")

    @staticmethod
    def _render_ai_card(item: AIKOAnalysis, *, expanded: bool = False) -> None:
        cat_color = {
            KOCategory.HARDWARE_FAILURE: "amber",
            KOCategory.NETWORK_TIMEOUT: "orange",
            KOCategory.CONFIG_ISSUE: "indigo",
            KOCategory.SOFTWARE_BUG: "rose",
        }.get(item.category, "rose")

        with ui.expansion(value=expanded).classes(
            "w-full bg-slate-950/90 border border-rose-900/60 rounded-xl overflow-hidden"
        ).props("dark dense") as exp:
            with exp.add_slot("header"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 pr-2"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("bug_report", size="xs").classes("text-rose-400")
                        ui.label(item.test_name).classes("text-xs font-bold mono-font text-rose-300")
                    with ui.row().classes("items-center gap-2"):
                        ui.badge(item.category.value, color=cat_color).classes("px-2 py-0.5 text-[11px]")
                        ui.badge(item.source.upper(), color="slate").props("outline").classes("text-[11px]")

            with ui.column().classes("w-full gap-2 text-xs p-3 pt-1"):
                with ui.element("div").classes("w-full bg-rose-950/30 border border-rose-900/40 rounded-lg p-2.5"):
                    ui.label("Cause racine probable").classes("text-rose-300 font-semibold mb-0.5")
                    ui.label(item.root_cause).classes("text-slate-200 leading-relaxed")
                with ui.element("div").classes("w-full bg-emerald-950/30 border border-emerald-900/40 rounded-lg p-2.5"):
                    ui.label("Action corrective recommandée").classes("text-emerald-300 font-semibold mb-0.5")
                    ui.label(item.corrective_action).classes("text-emerald-100 leading-relaxed")
