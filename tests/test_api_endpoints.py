"""Unit tests for FastAPI REST endpoints via TestClient."""

from unittest.mock import AsyncMock, MagicMock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.ci_runner import build_simulated_junit_xml, fetch_github_runs
from app.main import register_api_routes
from app.models.database import init_db
from app.models.schemas import BenchConfig


def _create_test_client(tmp_path) -> TestClient:
    db_file = tmp_path / "test_api.db"
    init_db(f"sqlite:///{db_file}")
    test_app = FastAPI()
    register_api_routes(test_app)
    return TestClient(test_app)


def test_health_and_validate_bench(tmp_path, sample_bench_yaml: str) -> None:
    client = _create_test_client(tmp_path)

    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    val_resp = client.post("/api/benches/validate", json={"yaml_content": sample_bench_yaml})
    assert val_resp.status_code == 200
    assert val_resp.json()["bench_id"] == "HIL-BENCH-01"

    bad_resp = client.post("/api/benches/validate", json={"yaml_content": "bench_id: ["})
    assert bad_resp.status_code == 422


def test_ci_generate_and_run_endpoints(tmp_path, sample_bench_yaml: str) -> None:
    client = _create_test_client(tmp_path)
    client.post("/api/benches/save", json={"yaml_content": sample_bench_yaml})

    gen_resp = client.post(
        "/api/ci/generate",
        json={"bench_id": "HIL-BENCH-01", "campaign_name": "Smoke_CI", "engine": "gitlab"},
    )
    assert gen_resp.status_code == 200
    assert gen_resp.json()["filename"] == ".gitlab-ci.yml"

    run_resp = client.post(
        "/api/ci/run",
        json={"bench_id": "HIL-BENCH-01", "campaign_name": "Smoke_CI", "engine": "jenkins"},
    )
    assert run_resp.status_code == 200
    data = run_resp.json()
    assert data["mode"] == "simulator"
    assert data["summary"]["total"] == 40
    assert data["summary"]["failed"] == 5


def test_polarion_coverage_and_sync_endpoints(
    tmp_path, sample_bench: BenchConfig, sample_reqif_xml: str
) -> None:
    client = _create_test_client(tmp_path)
    junit_xml = build_simulated_junit_xml(sample_bench, "API_Campaign")

    cov_resp = client.post(
        "/api/polarion/coverage",
        json={"reqif_xml": sample_reqif_xml, "junit_xml": junit_xml},
    )
    assert cov_resp.status_code == 200
    cov_data = cov_resp.json()
    assert cov_data["total_requirements"] == 16
    assert cov_data["covered_requirements"] == 15

    sync_resp = client.post(
        "/api/polarion/sync",
        json={"reqif_xml": sample_reqif_xml, "junit_xml": junit_xml},
    )
    assert sync_resp.status_code == 200
    assert "REQ-IF" in sync_resp.text
    assert "Passed" in sync_resp.text

    json_resp = client.post(
        "/api/polarion/reqif-to-json",
        json={"reqif_xml": sample_reqif_xml, "junit_xml": junit_xml},
    )
    assert json_resp.status_code == 200
    doc_data = json_resp.json()
    assert doc_data["summary"]["total_requirements"] == 16
    assert doc_data["requirements"][0]["req_id"] == "REQ-HIL-001"


@pytest.mark.asyncio
async def test_fetch_github_runs_mocked() -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "workflow_runs": [
            {
                "id": 98765,
                "name": "HIL CI",
                "head_branch": "main",
                "status": "completed",
                "conclusion": "success",
                "html_url": "https://github.com/org/repo/actions/runs/98765",
            }
        ]
    }
    mock_client = AsyncMock()
    mock_client.get.return_value = mock_resp

    runs = await fetch_github_runs("org", "repo", "ghp_test", http_client=mock_client)
    assert len(runs) == 1
    assert runs[0]["id"] == 98765
    assert runs[0]["conclusion"] == "success"
