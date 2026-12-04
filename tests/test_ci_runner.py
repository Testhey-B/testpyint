"""Unit tests for CI runner (simulator with progress callback + mocked GitLab/Jenkins/GitHub)."""

import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import pytest

from app.config import Settings
from app.core.ci_runner import _fetch_github_latest_run, _find_eq_by_type, run_ci_pipeline
from app.models.schemas import BenchConfig, CIEngine


@pytest.mark.asyncio
async def test_run_simulator_with_progress_callback(sample_bench: BenchConfig) -> None:
    events: list[tuple[float, str]] = []

    async def _cb(progress: float, line: str) -> None:
        events.append((progress, line))

    res = await run_ci_pipeline(
        bench=sample_bench,
        campaign_name="Sim_Progress",
        engine=CIEngine.GITLAB,
        settings=Settings(),
        on_progress=_cb,
        step_delay_s=0.0,
    )
    assert res.mode == "simulator"
    assert res.status == "failed"
    assert len(events) == 7
    assert events[-1][0] == 1.0


@pytest.mark.asyncio
async def test_trigger_gitlab_mocked(monkeypatch, sample_bench: BenchConfig) -> None:
    mock_pipeline = SimpleNamespace(id=42, web_url="https://gitlab.local/p/42")
    mock_project = MagicMock()
    mock_project.pipelines.create.return_value = mock_pipeline
    mock_gl = MagicMock()
    mock_gl.projects.get.return_value = mock_project
    fake_module = SimpleNamespace(Gitlab=MagicMock(return_value=mock_gl))
    monkeypatch.setitem(sys.modules, "gitlab", fake_module)

    cfg = Settings(gitlab_url="https://gitlab.local", gitlab_token="tok", gitlab_project_id="99")
    progress_calls: list[float] = []

    async def _cb(p: float, _line: str) -> None:
        progress_calls.append(p)

    res = await run_ci_pipeline(sample_bench, "GL_Camp", CIEngine.GITLAB, settings=cfg, on_progress=_cb)
    assert res.mode == "gitlab"
    assert res.status == "running"
    assert "Pipeline #42" in res.logs
    assert progress_calls == [0.25, 1.0]


@pytest.mark.asyncio
async def test_trigger_jenkins_mocked(monkeypatch, sample_bench: BenchConfig) -> None:
    mock_server = MagicMock()
    mock_server.build_job.return_value = 777
    fake_module = SimpleNamespace(Jenkins=MagicMock(return_value=mock_server))
    monkeypatch.setitem(sys.modules, "jenkins", fake_module)

    cfg = Settings(jenkins_url="https://jenkins.local", jenkins_user="ci", jenkins_token="tok", jenkins_job_name="hil-job")
    res = await run_ci_pipeline(sample_bench, "JK_Camp", CIEngine.JENKINS, settings=cfg)
    assert res.mode == "jenkins"
    assert res.status == "running"
    assert "queue_id=777" in res.logs


@pytest.mark.asyncio
async def test_fetch_github_latest_run_variants(sample_bench: BenchConfig) -> None:
    cfg = Settings(github_token="ghp_x", github_owner="org", github_repo="repo")

    # 1. Success run
    resp_ok = MagicMock()
    resp_ok.raise_for_status = MagicMock()
    resp_ok.json.return_value = {
        "workflow_runs": [{"id": 1, "name": "CI", "status": "completed", "conclusion": "success", "head_branch": "main", "html_url": "u"}]
    }
    client_ok = AsyncMock()
    client_ok.get.return_value = resp_ok
    res_ok = await _fetch_github_latest_run(sample_bench, "GH", cfg, "RUN-1", None, http_client=client_ok)
    assert res_ok.mode == "github"
    assert res_ok.status == "passed"

    # 2. Failed run
    resp_ko = MagicMock()
    resp_ko.raise_for_status = MagicMock()
    resp_ko.json.return_value = {
        "workflow_runs": [{"id": 2, "name": "CI", "status": "completed", "conclusion": "failure", "head_branch": "main", "html_url": "u"}]
    }
    client_ko = AsyncMock()
    client_ko.get.return_value = resp_ko
    res_ko = await _fetch_github_latest_run(sample_bench, "GH", cfg, "RUN-2", None, http_client=client_ko)
    assert res_ko.status == "failed"

    # 3. Empty runs
    resp_empty = MagicMock()
    resp_empty.raise_for_status = MagicMock()
    resp_empty.json.return_value = {"workflow_runs": []}
    client_empty = AsyncMock()
    client_empty.get.return_value = resp_empty
    res_empty = await _fetch_github_latest_run(sample_bench, "GH", cfg, "RUN-3", None, http_client=client_empty)
    assert res_empty.status == "passed"


def test_find_eq_by_type_fallback() -> None:
    empty_bench = BenchConfig(bench_id="EMPTY-01", location="Lab", equipments=[])
    assert _find_eq_by_type(empty_bench, "oscilloscope") == ("UNKNOWN-EQ", "192.168.10.1")
