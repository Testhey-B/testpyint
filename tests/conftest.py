"""Shared pytest fixtures for HIL-Twin & Polarion ALM POC."""

from pathlib import Path
import pytest

from app.core.yaml_parser import parse_bench_yaml
from app.models.schemas import BenchConfig

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


@pytest.fixture
def sample_bench_yaml() -> str:
    return (SAMPLES_DIR / "paillasse_hil_01.yaml").read_text(encoding="utf-8")


@pytest.fixture
def sample_bench(sample_bench_yaml: str) -> BenchConfig:
    return parse_bench_yaml(sample_bench_yaml)


@pytest.fixture
def sample_reqif_xml() -> str:
    return (SAMPLES_DIR / "sample_polarion_export.reqif").read_text(encoding="utf-8")
