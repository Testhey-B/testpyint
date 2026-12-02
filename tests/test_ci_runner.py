"""Unit tests for CI runner GitLab URL/project normalization."""

from app.core.ci_runner import _normalize_gitlab_config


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
