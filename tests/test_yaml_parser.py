"""Unit tests for YAML parser and Pydantic bench validation."""

import pytest

from app.core.yaml_parser import BenchYAMLParseError, dump_bench_yaml, move_equipment, parse_bench_yaml
from app.models.schemas import BenchConfig


def test_parse_nominal_sample_bench(sample_bench_yaml: str) -> None:
    bench = parse_bench_yaml(sample_bench_yaml)
    assert isinstance(bench, BenchConfig)
    assert bench.bench_id == "HIL-BENCH-01"
    assert len(bench.equipments) == 5
    assert bench.grid.cols == 4
    assert bench.grid.rows == 3


def test_roundtrip_dump_and_parse(sample_bench: BenchConfig) -> None:
    dumped = dump_bench_yaml(sample_bench)
    reparsed = parse_bench_yaml(dumped)
    assert reparsed.bench_id == sample_bench.bench_id
    assert len(reparsed.equipments) == len(sample_bench.equipments)


def test_out_of_grid_coordinates_rejected(sample_bench_yaml: str) -> None:
    bad_yaml = sample_bench_yaml.replace("x: 3\n      y: 0", "x: 9\n      y: 0")
    with pytest.raises(BenchYAMLParseError, match="hors grille"):
        parse_bench_yaml(bad_yaml)


def test_duplicate_position_conflict_rejected(sample_bench_yaml: str) -> None:
    bad_yaml = sample_bench_yaml.replace("x: 3\n      y: 0", "x: 0\n      y: 0")
    with pytest.raises(BenchYAMLParseError, match="Conflit d'emplacement"):
        parse_bench_yaml(bad_yaml)


def test_duplicate_ip_conflict_rejected(sample_bench_yaml: str) -> None:
    bad_yaml = sample_bench_yaml.replace("192.168.10.15", "192.168.10.11")
    with pytest.raises(BenchYAMLParseError, match="Conflit d'adresse IP"):
        parse_bench_yaml(bad_yaml)


def test_invalid_yaml_syntax_rejected() -> None:
    with pytest.raises(BenchYAMLParseError, match="Erreur de syntaxe YAML"):
        parse_bench_yaml("bench_id: HIL-01\n  equipments: [unclosed")


def test_move_equipment_success_and_conflict(sample_bench: BenchConfig) -> None:
    moved = move_equipment(sample_bench, "OSC-TEK-01", 2, 1)
    osc = next(eq for eq in moved.equipments if eq.id == "OSC-TEK-01")
    assert (osc.position.x, osc.position.y) == (2, 1)

    with pytest.raises(BenchYAMLParseError, match="Conflit d'emplacement"):
        move_equipment(sample_bench, "OSC-TEK-01", 0, 0)
