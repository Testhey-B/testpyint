"""YAML parser, validator, and serializer for HIL bench digital twins."""

import yaml
from pydantic import ValidationError

from app.models.schemas import BenchConfig, Position


class BenchYAMLParseError(ValueError):
    """Raised when YAML syntax or Pydantic bench validation fails."""


def parse_bench_yaml(yaml_text: str) -> BenchConfig:
    """Parse and strictly validate a YAML string into a BenchConfig model."""
    if not yaml_text or not yaml_text.strip():
        raise BenchYAMLParseError("Le contenu YAML est vide.")

    try:
        raw_data = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise BenchYAMLParseError(f"Erreur de syntaxe YAML : {exc}") from exc

    if not isinstance(raw_data, dict):
        raise BenchYAMLParseError("La racine du document YAML doit être un objet (mapping).")

    try:
        return BenchConfig.model_validate(raw_data)
    except ValidationError as exc:
        messages = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err["loc"])
            messages.append(f"{loc}: {err['msg']}" if loc else err["msg"])
        raise BenchYAMLParseError("Validation paillasse échouée : " + " | ".join(messages)) from exc


def dump_bench_yaml(bench: BenchConfig) -> str:
    """Serialize a BenchConfig model back to clean, deterministic YAML."""
    data = bench.model_dump(mode="json")
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, default_flow_style=False)


def move_equipment(bench: BenchConfig, equipment_id: str, new_x: int, new_y: int) -> BenchConfig:
    """Return a validated copy of BenchConfig with the given equipment moved to (new_x, new_y)."""
    data = bench.model_dump(mode="json")
    found = False
    for eq in data["equipments"]:
        if eq["id"] == equipment_id:
            eq["position"] = Position(x=new_x, y=new_y).model_dump()
            found = True
            break

    if not found:
        raise BenchYAMLParseError(f"Équipement introuvable : '{equipment_id}'")

    try:
        return BenchConfig.model_validate(data)
    except ValidationError as exc:
        messages = [err["msg"] for err in exc.errors()]
        raise BenchYAMLParseError("Déplacement impossible : " + " | ".join(messages)) from exc
