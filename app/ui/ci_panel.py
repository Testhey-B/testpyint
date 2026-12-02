"""CI-as-Code generator and execution panel (GitLab CI & Jenkins + built-in simulator)."""

from typing import Awaitable, Callable
from nicegui import ui

from app.config import get_settings
from app.core.ci_generator import generate_pipeline
from app.core.ci_runner import fetch_github_runs, run_ci_pipeline
from app.models.schemas import BenchConfig, CIEngine, CIRunResponse


class CIPanelView:
    """UI panel for generating .gitlab-ci.yml / Jenkinsfile / GitHub Actions and running pipelines."""

    def __init__(
        self,
        get_bench: Callable[[], BenchConfig],
        on_run_completed: Callable[[CIRunResponse], Awaitable[None]] | None = None,
    ) -> None:
        self.get_bench = get_bench
        self.on_run_completed = on_run_completed
        self.engine = CIEngine.GITLAB
        self.campaign_name = "HIL_Powertrain_Regression"

        cfg = get_settings()
        self.gh_owner = cfg.github_owner
        self.gh_repo = cfg.github_repo
        self.gh_token = cfg.github_token

        self.preview_code: ui.codemirror | None = None
        self.progress_bar: ui.linear_progress | None = None
        self.log_area: ui.log | None = None
        self.status_badge: ui.badge | None = None
        self.run_button: ui.button | None = None
        self.error_banner: ui.row | None = None
        self.error_label: ui.label | None = None

    def build(self) -> None:
        with ui.column().classes("w-full gap-3"):
            with ui.row().classes("w-full items-end gap-3 flex-wrap"):
                ui.select(
                    options={
                        CIEngine.GITLAB.value: "GitLab CI (.gitlab-ci.yml)",
                        CIEngine.JENKINS.value: "Jenkins (Jenkinsfile)",
                        CIEngine.GITHUB.value: "GitHub Actions (hil-ci.yml)",
                    },
                    value=self.engine.value,
                    label="Moteur CI",
                    on_change=self._on_engine_change,
                ).classes("w-60").props("dark outlined dense")

                ui.input(
                    label="Campagne de tests",
                    value=self.campaign_name,
                    on_change=lambda e: self._on_campaign_change(e.value),
                ).classes("flex-1 min-w-[180px]").props("dark outlined dense")

                ui.button(
                    "Générer Pipeline",
                    icon="code",
                    on_click=self.refresh_preview,
                ).props("outline color=sky dense").classes("h-10 px-3")

                self.run_button = ui.button(
                    "Lancer Pipeline",
                    icon="play_arrow",
                    on_click=self._launch_pipeline,
                ).props("color=emerald dense").classes("h-10 px-4")

            with ui.expansion("Connexion GitHub Actions (Résultats réels)", icon="hub").classes(
                "w-full bg-slate-950 border border-slate-800 rounded-lg text-xs"
            ):
                with ui.row().classes("w-full items-end gap-2 p-2 flex-wrap"):
                    ui.input(
                        label="Owner GitHub",
                        value=self.gh_owner,
                        on_change=lambda e: setattr(self, "gh_owner", (e.value or "").strip()),
                    ).classes("w-36").props("dark outlined dense")
                    ui.input(
                        label="Repository",
                        value=self.gh_repo,
                        on_change=lambda e: setattr(self, "gh_repo", (e.value or "").strip()),
                    ).classes("w-40").props("dark outlined dense")
                    ui.input(
                        label="GitHub Token (PAT)",
                        value=self.gh_token,
                        password=True,
                        password_toggle_button=True,
                        on_change=lambda e: setattr(self, "gh_token", (e.value or "").strip()),
                    ).classes("flex-1 min-w-[180px]").props("dark outlined dense")
                    ui.button(
                        "Récupérer Runs GitHub",
                        icon="cloud_download",
                        on_click=self._fetch_github_results,
                    ).props("outline color=cyan dense").classes("h-10 px-3")

            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Aperçu CI-as-Code généré").classes("text-xs font-semibold uppercase tracking-wider text-slate-400")
                self.status_badge = ui.badge("PRÊT", color="slate").props("outline")

            self.preview_code = ui.codemirror(
                value="",
                language="YAML",
                theme="oneDark",
            ).classes("w-full h-56")

            self.progress_bar = ui.linear_progress(value=0.0, show_value=False).props("color=cyan rounded").classes("w-full")

            with ui.row().classes(
                "w-full items-center gap-2 bg-rose-950/80 border border-rose-800 rounded-xl px-3.5 py-2.5 hidden"
            ) as self.error_banner:
                ui.icon("error_outline", size="sm").classes("text-rose-400 shrink-0")
                self.error_label = ui.label("").classes("text-xs mono-font text-rose-200 flex-1")

            ui.label("Logs d'exécution temps réel").classes("text-xs font-semibold uppercase tracking-wider text-slate-400")
            self.log_area = ui.log(max_lines=100).classes(
                "w-full h-44 bg-slate-950 border border-slate-800 rounded-lg p-2 text-xs mono-font text-slate-200"
            )

            self.refresh_preview()

    def _on_engine_change(self, e) -> None:
        self.engine = CIEngine(e.value)
        self.refresh_preview()

    def _on_campaign_change(self, value: str) -> None:
        self.campaign_name = value or "HIL_Powertrain_Regression"
        self.refresh_preview()

    def refresh_preview(self) -> None:
        bench = self.get_bench()
        generated = generate_pipeline(bench, engine=self.engine, campaign_name=self.campaign_name)
        if self.preview_code:
            self.preview_code.language = "Groovy" if self.engine == CIEngine.JENKINS else "YAML"
            self.preview_code.value = generated.content

    def _show_error(self, message: str) -> None:
        if self.error_label and self.error_banner:
            self.error_label.text = message
            self.error_banner.classes(remove="hidden")

    def _clear_error(self) -> None:
        if self.error_banner:
            self.error_banner.classes(add="hidden")

    async def _fetch_github_results(self) -> None:
        self._clear_error()
        if not self.gh_owner or not self.gh_repo or not self.gh_token:
            msg = "Renseignez Owner, Repository et Token GitHub (ou configurez .env)."
            self._show_error(msg)
            ui.notify(msg, type="warning")
            return
        if self.log_area:
            self.log_area.clear()
            self.log_area.push(f"[GITHUB] Connexion à api.github.com/repos/{self.gh_owner}/{self.gh_repo}...")
        try:
            runs = await fetch_github_runs(owner=self.gh_owner, repo=self.gh_repo, token=self.gh_token, per_page=5)
            if not runs:
                if self.log_area:
                    self.log_area.push("[GITHUB] Aucun workflow run trouvé sur ce dépôt.")
                ui.notify("Aucun run GitHub Actions trouvé", type="info")
                return
            for r in runs:
                conclusion = r.get("conclusion") or r.get("status", "unknown")
                line = f"[GITHUB] #{r.get('id')} | {r.get('name')} | branch={r.get('head_branch')} | {conclusion} | {r.get('html_url')}"
                if self.log_area:
                    self.log_area.push(line)
            latest_conc = runs[0].get("conclusion") or runs[0].get("status", "unknown")
            if self.status_badge:
                self.status_badge.text = f"GITHUB: {str(latest_conc).upper()}"
                self.status_badge.props(f"color={'emerald' if latest_conc == 'success' else 'rose'}")
            if self.progress_bar:
                self.progress_bar.value = 1.0
            if latest_conc in ("failure", "cancelled", "timed_out"):
                self._show_error(f"Le dernier run GitHub Actions s'est terminé en échec ({latest_conc}).")
            ui.notify(f"{len(runs)} runs GitHub Actions récupérés", type="positive")
        except Exception as exc:
            err_msg = f"Erreur GitHub API : {exc}"
            if self.log_area:
                self.log_area.push(f"[GITHUB ERROR] {exc}")
            if self.status_badge:
                self.status_badge.text = "ERREUR GITHUB"
                self.status_badge.props("color=rose")
            self._show_error(err_msg)
            ui.notify(err_msg, type="negative")

    async def _launch_pipeline(self) -> None:
        self._clear_error()
        if self.run_button:
            self.run_button.disable()
        if self.log_area:
            self.log_area.clear()
        if self.progress_bar:
            self.progress_bar.props("color=cyan rounded")
            self.progress_bar.value = 0.05
        if self.status_badge:
            self.status_badge.text = "EN COURS..."
            self.status_badge.props("color=amber")

        bench = self.get_bench()

        async def _on_progress(progress: float, line: str) -> None:
            if self.progress_bar:
                self.progress_bar.value = progress
            if self.log_area:
                self.log_area.push(line)

        try:
            result = await run_ci_pipeline(
                bench=bench,
                campaign_name=self.campaign_name,
                engine=self.engine,
                on_progress=_on_progress,
                step_delay_s=0.25,
            )
            if self.status_badge:
                is_ok = result.status == "passed"
                self.status_badge.text = f"{result.mode.upper()} : {result.summary.passed}/{result.summary.total} OK"
                self.status_badge.props(f"color={'emerald' if is_ok else 'rose'}")
            if result.summary.failed > 0 or result.summary.errors > 0:
                if self.progress_bar:
                    self.progress_bar.props("color=rose rounded")
                ko_count = result.summary.failed + result.summary.errors
                self._show_error(
                    f"Exécution terminée avec {ko_count} test(s) en KO ({result.run_id}). "
                    "Consultez les onglets « Analyse IA & KO » et « Tickets Jira »."
                )
            if self.on_run_completed:
                await self.on_run_completed(result)
            ui.notify(
                f"Campagne {result.run_id} terminée ({result.summary.failed} KO)",
                type="warning" if result.summary.failed else "positive",
            )
        except Exception as exc:
            err_msg = f"Échec critique lors de l'exécution de la pipeline : {exc}"
            if self.log_area:
                self.log_area.push(f"[ERROR] {err_msg}")
            if self.progress_bar:
                self.progress_bar.props("color=rose rounded")
                self.progress_bar.value = 1.0
            if self.status_badge:
                self.status_badge.text = "ERREUR EXÉCUTION"
                self.status_badge.props("color=rose")
            self._show_error(err_msg)
            ui.notify(err_msg, type="negative")
        finally:
            if self.run_button:
                self.run_button.enable()
