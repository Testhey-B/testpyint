"""Dark Mode Ingénierie theme constants, CSS, typography, and UI helpers."""

from nicegui import ui

from app.models.schemas import EquipmentStatus, EquipmentType

ENGINEERING_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

body {
    background: radial-gradient(circle at top left, #0b132b 0%, #020617 45%, #020617 100%) !important;
    color: #f1f5f9 !important;
    font-family: 'Inter', system-ui, -apple-system, sans-serif;
    line-height: 1.5;
}
.mono-font {
    font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace !important;
}
.q-drawer {
    background-color: #0b1120 !important;
    border-left: 1px solid #1e293b !important;
}
.cm-editor {
    border-radius: 0.75rem;
    border: 1px solid #1e293b;
    font-size: 13px;
    line-height: 1.55;
}
.q-tab {
    text-transform: none !important;
    font-weight: 500 !important;
    letter-spacing: 0.01em !important;
}
::-webkit-scrollbar {
    width: 7px;
    height: 7px;
}
::-webkit-scrollbar-track {
    background: #020617;
}
::-webkit-scrollbar-thumb {
    background: #1e293b;
    border-radius: 9999px;
}
::-webkit-scrollbar-thumb:hover {
    background: #334155;
}
"""


def apply_engineering_theme() -> None:
    """Apply dark engineering palette, fonts, and custom CSS."""
    ui.dark_mode().enable()
    ui.colors(
        primary="#38bdf8",
        secondary="#818cf8",
        accent="#22d3ee",
        dark="#020617",
        positive="#10b981",
        negative="#f43f5e",
        warning="#f59e0b",
        info="#38bdf8",
    )
    ui.add_head_html(f"<style>{ENGINEERING_CSS}</style>")


def status_led_classes(status: EquipmentStatus) -> tuple[str, str]:
    """Return (dot_color_class, label_text) for an equipment status."""
    mapping = {
        EquipmentStatus.ONLINE: ("bg-emerald-400 shadow-[0_0_8px_#34d399]", "ONLINE"),
        EquipmentStatus.DEGRADED: ("bg-amber-400 shadow-[0_0_8px_#fbbf24]", "DEGRADED"),
        EquipmentStatus.OFFLINE: ("bg-rose-500 shadow-[0_0_8px_#f43f5e]", "OFFLINE"),
        EquipmentStatus.MAINTENANCE: ("bg-sky-400 shadow-[0_0_8px_#38bdf8]", "MAINT."),
    }
    return mapping.get(status, ("bg-slate-400", "UNKNOWN"))


def equipment_icon(eq_type: EquipmentType) -> str:
    """Return Material icon name for each equipment type."""
    return {
        EquipmentType.OSCILLOSCOPE: "ssid_chart",
        EquipmentType.ALIMENTATION: "bolt",
        EquipmentType.CARTE_CIBLE: "memory",
        EquipmentType.SONDE: "sensors",
    }.get(eq_type, "devices")


def equipment_accent_classes(eq_type: EquipmentType) -> tuple[str, str]:
    """Return (top_border_accent, icon_color_class) for each equipment type."""
    return {
        EquipmentType.OSCILLOSCOPE: ("border-t-violet-400", "text-violet-400"),
        EquipmentType.ALIMENTATION: ("border-t-amber-400", "text-amber-400"),
        EquipmentType.CARTE_CIBLE: ("border-t-sky-400", "text-sky-400"),
        EquipmentType.SONDE: ("border-t-emerald-400", "text-emerald-400"),
    }.get(eq_type, ("border-t-slate-500", "text-slate-400"))
