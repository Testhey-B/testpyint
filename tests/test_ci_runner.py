"""Unit tests for CI runner GitLab URL/project normalization and HIL simulator."""

from app.core.ci_runner import _normalize_gitlab_config, build_simulated_junit_xml
from app.core.junit_parser import parse_junit_xml
from app.models.schemas import BenchConfig


def test_normalize_gitlab_config_extracts_namespace_from_gitlab_com_url() -> None:
    url, project_id = _normalize_gitlab_config("https://gitlab.com/Testhey-B/", "testpyint")
    assert url == "https://gitlab.com"
    assert project_id == "Testhey-B/testpyint"


def test_normalize_gitlab_config_avoids_duplicate_project_name() -> None:
    url, project_id = _normalize_gitlab_config("https://gitlab.com/Testhey-B/testpyint/", "testpyint")
    assert url == "https://gitlab.com"
    assert project_id == "Testhey-B/testpyint"


def test_normalize_gitlab_config_keeps_numeric_id_and_self_hosted_url() -> None:
    url, project_id = _normalize_gitlab_config("https://gitlab.com/Testhey-B/", "123456")
    assert url == "https://gitlab.com"
    assert project_id == "123456"

    sh_url, sh_project = _normalize_gitlab_config("https://git.internal.corp/gitlab/", "group/proj")
    assert sh_url == "https://git.internal.corp/gitlab"
    assert sh_project == "group/proj"


def test_build_simulated_junit_xml_has_40_tests_and_5_ko(sample_bench: BenchConfig) -> None:
    xml_str = build_simulated_junit_xml(sample_bench, "Regression_40")
    summary = parse_junit_xml(xml_str)
    assert summary.total == 40
    assert summary.passed == 35
    assert summary.failed == 5
    assert summary.errors == 0

