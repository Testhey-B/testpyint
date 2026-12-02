"""Interactive 2D Digital Twin bench grid, SVG connections, right drawer specs, and bidirectional YAML editor."""

from typing import Callable
import yaml
from nicegui import ui

from app.core.yaml_parser import BenchYAMLParseError, dump_bench_yaml, move_equipment, parse_bench_yaml
from app.models.schemas import BenchConfig, Equipment
from app.ui.theme import equipment_accent_classes, equipment_icon, status_led_classes


class BenchTwinView:
    """Manages the synchronized 2D bench plan, YAML CodeMirror editor, and equipment detail drawer."""

    def __init__(
        self,
        initial_yaml: str,
        on_bench_updated: Callable[[BenchConfig, str], None] | None = None,
    ) -> None:
        self.yaml_text = initial_yaml
        self.bench: BenchConfig = parse_bench_yaml(initial_yaml)
        self.on_bench_updated = on_bench_updated
        self.selected_equipment_id: str | None = None
        self.moving_equipment_id: str | None = None
        self._syncing_editor = False

        self.grid_container: ui.column | None = None
        self.error_banner: ui.label | None = None
        self.editor: ui.codemirror | None = None
        self.drawer: ui.right_drawer | None = None
        self.drawer_content: ui.column | None = None
        self.move_hint_label: ui.label | None = None

    def build_drawer(self) -> ui.right_drawer:
        """Create the slide-over right drawer displaying full equipment technical specs."""
        self.drawer = (
            ui.right_drawer(value=False, fixed=True)
            .props("overlay bordered width=480")
            .classes("bg-slate-900 text-slate-100 border-l border-slate-800 p-5")
        )
        with self.drawer:
            self.drawer_content = ui.column().classes("w-full h-full overflow-y-auto pr-1 gap-3.5")
        return self.drawer

    def build_visual_pane(self) -> None:
        """Render the left pane: bench header, 2D interactive grid + SVG connections."""
        with ui.card().classes(
            "w-full bg-slate-900/90 border border-slate-800/90 p-5 rounded-2xl shadow-xl"
        ):
            with ui.row().classes("w-full items-start justify-between mb-4 gap-3"):
                with ui.column().classes("gap-1"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("grid_view", size="sm").classes("text-sky-400")
                        self.bench_title = ui.label(f"{self.bench.bench_id} — {self.bench.name}").classes(
                            "text-lg font-bold text-slate-100 tracking-tight"
                        )
                    self.bench_subtitle = ui.label(f"Localisation : {self.bench.location}").classes(
                        "text-xs text-slate-300 mono-font"
                    )
                with ui.row().classes("items-center gap-2"):
                    self.move_hint_label = ui.label("").classes(
                        "text-xs text-amber-300 bg-amber-950/60 border border-amber-800/70 "
                        "px-2.5 py-1 rounded-full mono-font hidden"
                    )
                    ui.badge(
                        f"{len(self.bench.equipments)} Équipements", color="sky"
                    ).props("outline").classes("px-2.5 py-1 text-xs font-medium")

            self.grid_container = ui.column().classes("w-full")
            self._render_grid()

    def build_yaml_pane(self) -> None:
        """Render the YAML CodeMirror editor with real-time validation and synchronization."""
        with ui.column().classes("w-full gap-3"):
            with ui.row().classes("w-full items-center justify-between"):
                with ui.column().classes("gap-0"):
                    ui.label("Configuration YAML (Synchronisation Bidirectionnelle)").classes(
                        "text-sm font-semibold text-slate-200"
                    )
                    ui.label("Modifiez le YAML pour mettre à jour le plan 2D en temps réel.").classes(
                        "text-xs text-slate-400"
                    )
                ui.button("Formater YAML", icon="auto_fix_high", on_click=self._format_yaml).props(
                    "outline dense size=sm color=sky"
                ).classes("px-3")

            self.error_banner = ui.label("").classes(
                "w-full text-xs text-rose-200 bg-rose-950/80 border border-rose-800 "
                "rounded-xl px-4 py-2.5 mono-font hidden"
            )

            self.editor = ui.codemirror(
                value=self.yaml_text,
                language="YAML",
                theme="oneDark",
                on_change=self._on_editor_change,
            ).classes("w-full h-[540px]")

    def _format_yaml(self) -> None:
        if not self.editor:
            return
        formatted = dump_bench_yaml(self.bench)
        self._set_editor_value(formatted)
        ui.notify("YAML formaté avec succès", type="positive")

    def _set_editor_value(self, new_yaml: str) -> None:
        self._syncing_editor = True
        self.yaml_text = new_yaml
        if self.editor:
            self.editor.value = new_yaml
        self._syncing_editor = False

    def _on_editor_change(self, e) -> None:
        if self._syncing_editor:
            return
        new_text = e.value or ""
        try:
            parsed = parse_bench_yaml(new_text)
        except BenchYAMLParseError as exc:
            if self.error_banner:
                self.error_banner.text = f"Erreur YAML : {exc}"
                self.error_banner.classes(remove="hidden")
            return

        if self.error_banner:
            self.error_banner.classes(add="hidden")

        self.bench = parsed
        self.yaml_text = new_text
        self.bench_title.text = f"{self.bench.bench_id} — {self.bench.name}"
        self.bench_subtitle.text = f"Localisation : {self.bench.location}"
        self._render_grid()
        if self.selected_equipment_id:
            eq = self._get_equipment(self.selected_equipment_id)
            if eq:
                self._populate_drawer(eq)
        if self.on_bench_updated:
            self.on_bench_updated(self.bench, self.yaml_text)

    def _get_equipment(self, eq_id: str) -> Equipment | None:
        for eq in self.bench.equipments:
            if eq.id == eq_id:
                return eq
        return None

    def _start_move(self, eq_id: str) -> None:
        self.moving_equipment_id = eq_id
        if self.move_hint_label:
            self.move_hint_label.text = f"Déplacement : cliquez une case libre pour {eq_id}"
            self.move_hint_label.classes(remove="hidden")
        self._render_grid()

    def _handle_cell_click(self, x: int, y: int) -> None:
        if not self.moving_equipment_id:
            return
        eq_id = self.moving_equipment_id
        self.moving_equipment_id = None
        if self.move_hint_label:
            self.move_hint_label.classes(add="hidden")
        try:
            updated_bench = move_equipment(self.bench, eq_id, x, y)
        except BenchYAMLParseError as exc:
            ui.notify(str(exc), type="negative")
            self._render_grid()
            return

        self.bench = updated_bench
        new_yaml = dump_bench_yaml(updated_bench)
        self._set_editor_value(new_yaml)
        self._render_grid()
        eq = self._get_equipment(eq_id)
        if eq and self.drawer and self.drawer.value:
            self._populate_drawer(eq)
        if self.on_bench_updated:
            self.on_bench_updated(self.bench, new_yaml)
        ui.notify(f"{eq_id} déplacé en ({x}, {y})", type="positive")

    def _open_equipment_drawer(self, eq: Equipment) -> None:
        self.selected_equipment_id = eq.id
        self._render_grid()
        self._populate_drawer(eq)
        if self.drawer:
            self.drawer.value = True

    def _populate_drawer(self, eq: Equipment) -> None:
        if not self.drawer_content:
            return
        self.drawer_content.clear()
        dot_cls, status_txt = status_led_classes(eq.status)
        _, icon_cls = equipment_accent_classes(eq.type)

        eq_dump = eq.model_dump(mode="json")
        specs_data = eq_dump.pop("specs", {})
        general_yaml = yaml.safe_dump(eq_dump, sort_keys=False, allow_unicode=True, default_flow_style=False)
        specs_yaml = yaml.safe_dump(specs_data, sort_keys=False, allow_unicode=True, default_flow_style=False)

        with self.drawer_content:
            with ui.row().classes("w-full items-center justify-between"):
                with ui.row().classes("items-center gap-2.5"):
                    ui.icon(equipment_icon(eq.type), size="md").classes(icon_cls)
                    ui.label(eq.id).classes("text-lg font-bold mono-font text-slate-100")
                ui.button(icon="close", on_click=lambda: setattr(self.drawer, "value", False)).props(
                    "flat round dense color=slate"
                )

            ui.label(eq.name).classes("text-sm text-slate-200 font-medium leading-snug")
            with ui.row().classes("items-center justify-between w-full bg-slate-950 px-3.5 py-2 rounded-xl border border-slate-800"):
                with ui.row().classes("items-center gap-2"):
                    ui.html(f'<span class="inline-block w-2.5 h-2.5 rounded-full {dot_cls}"></span>')
                    ui.label(status_txt).classes("text-xs font-semibold mono-font text-slate-100")
                    ui.label(f"• {eq.type.value}").classes("text-xs text-slate-400 mono-font")
                ui.button(
                    "Déplacer",
                    icon="open_with",
                    on_click=lambda: self._start_move(eq.id),
                ).props("flat dense size=sm color=amber")

            drawer_err = ui.label("").classes(
                "w-full text-xs text-rose-200 bg-rose-950/80 border border-rose-800 "
                "rounded-xl px-3 py-2 mono-font hidden"
            )

            def _apply_object_yaml(notify_user: bool = False) -> None:
                try:
                    gen_obj = yaml.safe_load(general_editor.value or "")
                    specs_obj = yaml.safe_load(specs_editor.value or "")
                    if not isinstance(gen_obj, dict):
                        raise BenchYAMLParseError("Le YAML général de l'équipement doit être un objet.")
                    if specs_obj is None:
                        specs_obj = {}
                    if not isinstance(specs_obj, dict):
                        raise BenchYAMLParseError("Le YAML des spécifications doit être un objet (clé/valeur).")

                    merged_eq = {**gen_obj, "specs": specs_obj}
                    bench_dict = self.bench.model_dump(mode="json")
                    target_id = self.selected_equipment_id or eq.id
                    replaced = False
                    for idx, item in enumerate(bench_dict["equipments"]):
                        if item["id"] == target_id:
                            bench_dict["equipments"][idx] = merged_eq
                            replaced = True
                            break
                    if not replaced:
                        raise BenchYAMLParseError(f"Équipement '{target_id}' introuvable.")

                    new_id = str(merged_eq.get("id", target_id))
                    if new_id != target_id:
                        for conn in bench_dict.get("connections", []):
                            if conn["source"] == target_id:
                                conn["source"] = new_id
                            if conn["target"] == target_id:
                                conn["target"] = new_id

                    updated_yaml = yaml.safe_dump(
                        bench_dict, sort_keys=False, allow_unicode=True, default_flow_style=False
                    )
                    updated_bench = parse_bench_yaml(updated_yaml)
                except (yaml.YAMLError, BenchYAMLParseError) as exc:
                    drawer_err.text = str(exc)
                    drawer_err.classes(remove="hidden")
                    return

                drawer_err.classes(add="hidden")
                self.bench = updated_bench
                self.selected_equipment_id = new_id
                formatted_yaml = dump_bench_yaml(updated_bench)
                self._set_editor_value(formatted_yaml)
                self._render_grid()
                if self.on_bench_updated:
                    self.on_bench_updated(self.bench, formatted_yaml)
                if notify_user:
                    ui.notify(f"{new_id} mis à jour depuis le YAML", type="positive")

            ui.label("Paramètres Objet & Réseau (YAML éditable)").classes(
                "text-xs font-semibold uppercase tracking-wider text-sky-400"
            )
            general_editor = ui.codemirror(
                value=general_yaml,
                language="YAML",
                theme="oneDark",
                on_change=lambda _: _apply_object_yaml(notify_user=False),
            ).classes("w-full h-52")

            ui.label("Spécifications Techniques (YAML éditable)").classes(
                "text-xs font-semibold uppercase tracking-wider text-amber-400"
            )
            specs_editor = ui.codemirror(
                value=specs_yaml,
                language="YAML",
                theme="oneDark",
                on_change=lambda _: _apply_object_yaml(notify_user=False),
            ).classes("w-full h-40")

            ui.button(
                "Appliquer les modifications YAML",
                icon="check",
                on_click=lambda: _apply_object_yaml(notify_user=True),
            ).props("color=sky").classes("w-full mt-1 py-2")

    @staticmethod
    def _spec_row(label: str, value: str) -> None:
        with ui.row().classes("w-full justify-between items-center py-0.5"):
            ui.label(label).classes("text-slate-400 text-xs")
            ui.label(value).classes("text-slate-100 text-xs mono-font font-medium")

    def _build_svg_connections(self) -> str:
        """Generate an SVG overlay drawing physical/logical links between equipment grid centers."""
        cols = self.bench.grid.cols
        rows = self.bench.grid.rows
        eq_map = {eq.id: eq for eq in self.bench.equipments}
        lines_svg = []
        for conn in self.bench.connections:
            src = eq_map.get(conn.source)
            tgt = eq_map.get(conn.target)
            if not src or not tgt:
                continue
            x1 = (src.position.x + 0.5) / cols * 100
            y1 = (src.position.y + 0.5) / rows * 100
            x2 = (tgt.position.x + 0.5) / cols * 100
            y2 = (tgt.position.y + 0.5) / rows * 100
            color = "#38bdf8" if "can" in conn.link_type or "telemetry" in conn.link_type else "#f59e0b"
            if "power" in conn.link_type:
                color = "#f43f5e"
            elif "sensor" in conn.link_type:
                color = "#10b981"
            lines_svg.append(
                f'<line x1="{x1:.2f}%" y1="{y1:.2f}%" x2="{x2:.2f}%" y2="{y2:.2f}%" '
                f'stroke="{color}" stroke-width="2" stroke-dasharray="6,4" stroke-opacity="0.55" />'
            )
        return (
            '<svg class="absolute inset-0 w-full h-full pointer-events-none" '
            'xmlns="http://www.w3.org/2000/svg">'
            + "".join(lines_svg)
            + "</svg>"
        )

    def _render_grid(self) -> None:
        if not self.grid_container:
            return
        self.grid_container.clear()

        cols = self.bench.grid.cols
        rows = self.bench.grid.rows
        pos_map = {(eq.position.x, eq.position.y): eq for eq in self.bench.equipments}

        with self.grid_container:
            with ui.element("div").classes("relative w-full bg-slate-950/90 border border-slate-800 rounded-2xl p-3.5"):
                ui.html(self._build_svg_connections())
                with ui.element("div").classes("relative z-10 grid gap-3").style(
                    f"grid-template-columns: repeat({cols}, minmax(0, 1fr));"
                ):
                    for y in range(rows):
                        for x in range(cols):
                            eq = pos_map.get((x, y))
                            if eq:
                                self._render_equipment_card(eq)
                            else:
                                self._render_empty_cell(x, y)

            if self.bench.connections:
                ui.label("Liaisons Matérielles").classes(
                    "text-[11px] font-semibold uppercase tracking-wider text-slate-400 mt-4 mb-1.5 px-1"
                )
                with ui.row().classes("w-full flex-wrap gap-2 px-1"):
                    for conn in self.bench.connections:
                        with ui.row().classes(
                            "items-center gap-1.5 bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1"
                        ):
                            ui.icon("cable", size="xs").classes("text-cyan-400")
                            ui.label(f"{conn.source} ↔ {conn.target}").classes("text-[11px] mono-font text-slate-200")
                            if conn.label:
                                ui.label(f"({conn.label})").classes("text-[11px] text-slate-400")

    def _render_equipment_card(self, eq: Equipment) -> None:
        dot_cls, status_txt = status_led_classes(eq.status)
        top_accent, icon_cls = equipment_accent_classes(eq.type)
        is_moving = self.moving_equipment_id == eq.id
        is_selected = self.selected_equipment_id == eq.id
        if is_moving:
            border_cls = "border-amber-400 ring-2 ring-amber-400/40"
        elif is_selected:
            border_cls = f"border-sky-400 border-t-2 {top_accent} ring-2 ring-sky-400/30 bg-slate-900"
        else:
            border_cls = f"border-slate-800 border-t-2 {top_accent} hover:border-sky-400/80 hover:bg-slate-900"

        with ui.card().on("click", lambda _, item=eq: self._open_equipment_drawer(item)).classes(
            f"cursor-pointer min-w-0 overflow-hidden bg-slate-900/95 border {border_cls} rounded-xl p-3 min-h-[132px] "
            "transition-all shadow-lg flex flex-col justify-between"
        ):
            with ui.row().classes("w-full items-center justify-between no-wrap gap-1"):
                ui.icon(equipment_icon(eq.type), size="sm").classes(f"{icon_cls} shrink-0")
                with ui.row().classes(
                    "items-center gap-1 bg-slate-950/90 px-1.5 py-0.5 rounded-full border border-slate-800 no-wrap shrink-0"
                ):
                    ui.html(f'<span class="inline-block w-2 h-2 rounded-full {dot_cls}"></span>')
                    ui.label(status_txt).classes("text-[9px] font-semibold mono-font text-slate-200 whitespace-nowrap")

            with ui.column().classes("gap-0.5 my-1 min-w-0 w-full"):
                ui.label(eq.id).classes("text-xs font-bold mono-font text-slate-100 truncate w-full")
                ui.label(eq.name).classes("text-[11px] text-slate-300 line-clamp-2 leading-snug")

            with ui.row().classes("w-full items-center justify-between pt-1.5 border-t border-slate-800/80 no-wrap gap-1"):
                ui.label(eq.ip_address).classes(
                    "text-[10px] mono-font text-cyan-300 bg-slate-950 px-1.5 py-0.5 rounded border border-slate-800 truncate min-w-0"
                )
                ui.button(
                    icon="open_with",
                    on_click=lambda e, eq_id=eq.id: self._start_move(eq_id),
                ).props("flat dense round size=xs color=slate").classes("shrink-0").tooltip("Déplacer")

    def _render_empty_cell(self, x: int, y: int) -> None:
        is_target = self.moving_equipment_id is not None
        cls = (
            "border-amber-400/80 bg-amber-950/25 hover:bg-amber-900/35 cursor-pointer"
            if is_target
            else "border-slate-800/70 bg-slate-950/40"
        )
        with ui.element("div").on("click", lambda _, cx=x, cy=y: self._handle_cell_click(cx, cy)).classes(
            f"border border-dashed {cls} rounded-xl min-h-[140px] flex items-center justify-center transition-colors"
        ):
            label = f"Déposer ({x},{y})" if is_target else f"({x}, {y})"
            txt_cls = "text-amber-300 font-semibold" if is_target else "text-slate-600"
            ui.label(label).classes(f"text-xs mono-font {txt_cls}")
