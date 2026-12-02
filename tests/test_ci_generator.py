"""Unit tests for dynamic GitLab CI and Jenkinsfile generation."""

import yaml

from app.core.ci_generator import generate_github_actions, generate_gitlab_ci, generate_jenkinsfile
from app.models.schemas import BenchConfig, CIEngine


def test_generate_gitlab_ci_valid_yaml_and_env_injection(sample_bench: BenchConfig) -> None:
    pipeline = generate_gitlab_ci(
        sample_bench,
        campaign_name="HIL_Regression_Nightly",
        runner_tags=["hil-lab-c", "baie-04"],
    )
    assert pipeline.engine == CIEngine.GITLAB
    assert pipeline.filename == ".gitlab-ci.yml"

    parsed = yaml.safe_load(pipeline.content)
    assert parsed["stages"] == ["prepare", "flash", "test", "report"]
    assert parsed["default"]["tags"] == ["hil-lab-c", "baie-04"]

    variables = parsed["variables"]
    assert variables["HIL_BENCH_ID"] == "HIL-BENCH-01"
    assert variables["HIL_CAMPAIGN_NAME"] == "HIL_Regression_Nightly"
    assert variables["HIL_EQ_PSU_KEYSIGHT_01_IP"] == "192.168.10.11"
    assert variables["HIL_EQ_ECU_VCU_TARGET_IP"] == "192.168.10.20"
    assert variables["HIL_EQ_OSC_TEK_01_PORT"] == "4000"


def test_generate_jenkinsfile_declarative_syntax_and_vars(sample_bench: BenchConfig) -> None:
    pipeline = generate_jenkinsfile(
        sample_bench,
        campaign_name="HIL_Powertrain_Smoke",
        runner_tags=["jenkins-hil-node"],
    )
    assert pipeline.engine == CIEngine.JENKINS
    assert pipeline.filename == "Jenkinsfile"

    content = pipeline.content
    assert "pipeline {" in content
    assert "agent { label 'jenkins-hil-node' }" in content
    assert "HIL_BENCH_ID = 'HIL-BENCH-01'" in content
    assert "HIL_EQ_PROBE_CAN_01_IP = '192.168.10.31'" in content
    assert "junit 'junit_results.xml'" in content


def test_generate_github_actions_workflow(sample_bench: BenchConfig) -> None:
    pipeline = generate_github_actions(
        sample_bench,
        campaign_name="HIL_GH_Validation",
        runner_tags=["self-hosted", "hil-lab"],
    )
    assert pipeline.engine == CIEngine.GITHUB
    assert pipeline.filename == ".github/workflows/hil-ci.yml"

    parsed = yaml.safe_load(pipeline.content)
    assert parsed["env"]["HIL_BENCH_ID"] == "HIL-BENCH-01"
    assert parsed["env"]["HIL_EQ_ECU_VCU_TARGET_IP"] == "192.168.10.20"
    assert parsed["jobs"]["hil-validation"]["runs-on"] == ["self-hosted", "hil-lab"]
