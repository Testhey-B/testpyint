"""Pydantic v2 schemas for bench digital twin, CI pipelines, JUnit results, AI analysis, and ReqIF."""

from datetime import datetime, timezone
from enum import Enum
from ipaddress import IPv4Address
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator


class EquipmentType(str, Enum):
    OSCILLOSCOPE = "oscilloscope"
    ALIMENTATION = "alimentation"
    CARTE_CIBLE = "carte_cible"
    SONDE = "sonde"


class EquipmentStatus(str, Enum):
    ONLINE = "online"
    DEGRADED = "degraded"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"


class Position(BaseModel):
    x: int = Field(..., ge=0, description="Colonne sur la grille (0-indexé)")
    y: int = Field(..., ge=0, description="Ligne sur la grille (0-indexé)")


class GridDimensions(BaseModel):
    cols: int = Field(default=4, ge=1, le=12)
    rows: int = Field(default=3, ge=1, le=12)


class Connection(BaseModel):
    source: str = Field(..., min_length=1)
    target: str = Field(..., min_length=1)
    link_type: str = Field(default="signal")
    label: str = Field(default="")


class Equipment(BaseModel):
    id: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=128)
    type: EquipmentType
    position: Position
    ip_address: str = Field(..., description="Adresse IPv4 de l'équipement")
    serial_number: str = Field(..., min_length=2, max_length=64)
    firmware_version: str = Field(default="1.0.0")
    status: EquipmentStatus = Field(default=EquipmentStatus.ONLINE)
    capabilities: list[str] = Field(default_factory=list)
    specs: dict[str, Any] = Field(default_factory=dict)

    @field_validator("ip_address")
    @classmethod
    def validate_ipv4(cls, value: str) -> str:
        try:
            IPv4Address(value)
        except ValueError as exc:
            raise ValueError(f"Adresse IPv4 invalide : '{value}'") from exc
        return value


class BenchConfig(BaseModel):
    bench_id: str = Field(..., min_length=2, max_length=64)
    name: str = Field(default="Paillasse HIL")
    location: str = Field(..., min_length=2, max_length=128)
    status: EquipmentStatus = Field(default=EquipmentStatus.ONLINE)
    grid: GridDimensions = Field(default_factory=GridDimensions)
    connections: list[Connection] = Field(default_factory=list)
    equipments: list[Equipment] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_bench_constraints(self) -> "BenchConfig":
        seen_ids: set[str] = set()
        seen_ips: dict[str, str] = {}
        seen_positions: dict[tuple[int, int], str] = {}

        for eq in self.equipments:
            if eq.id in seen_ids:
                raise ValueError(f"Conflit d'identifiant équipement dupliqué : '{eq.id}'")
            seen_ids.add(eq.id)

            if eq.position.x >= self.grid.cols or eq.position.y >= self.grid.rows:
                raise ValueError(
                    f"Équipement '{eq.id}' hors grille ({eq.position.x}, {eq.position.y}) "
                    f"pour une grille {self.grid.cols}x{self.grid.rows}"
                )

            pos_key = (eq.position.x, eq.position.y)
            if pos_key in seen_positions:
                other_id = seen_positions[pos_key]
                raise ValueError(
                    f"Conflit d'emplacement ({eq.position.x}, {eq.position.y}) "
                    f"entre '{other_id}' et '{eq.id}'"
                )
            seen_positions[pos_key] = eq.id

            if eq.ip_address in seen_ips:
                other_id = seen_ips[eq.ip_address]
                raise ValueError(
                    f"Conflit d'adresse IP '{eq.ip_address}' entre '{other_id}' et '{eq.id}'"
                )
            seen_ips[eq.ip_address] = eq.id

        for conn in self.connections:
            if conn.source not in seen_ids:
                raise ValueError(f"Connexion invalide : source inconnue '{conn.source}'")
            if conn.target not in seen_ids:
                raise ValueError(f"Connexion invalide : cible inconnue '{conn.target}'")

        return self


class CIEngine(str, Enum):
    GITLAB = "gitlab"
    JENKINS = "jenkins"
    GITHUB = "github"


class CIGenerateRequest(BaseModel):
    bench_id: str
    campaign_name: str = "HIL_Powertrain_Regression"
    engine: CIEngine = CIEngine.GITLAB
    runner_tags: list[str] = Field(default_factory=lambda: ["hil-bench", "hardware"])


class CIGeneratedPipeline(BaseModel):
    engine: CIEngine
    filename: str
    content: str
    env_vars: dict[str, str]


class TestCaseResult(BaseModel):
    name: str
    classname: str
    time_s: float = 0.0
    status: Literal["PASSED", "FAILED", "SKIPPED", "ERROR"]
    requirement_id: str | None = None
    equipment_id: str | None = None
    failure_message: str | None = None
    stacktrace: str | None = None


class JUnitSummary(BaseModel):
    suite_name: str
    total: int
    passed: int
    failed: int
    errors: int = 0
    skipped: int = 0
    duration_s: float = 0.0
    tests: list[TestCaseResult] = Field(default_factory=list)


class KOCategory(str, Enum):
    SOFTWARE_BUG = "Bug logiciel"
    HARDWARE_FAILURE = "Défaillance matérielle / banc"
    CONFIG_ISSUE = "Problème de configuration"
    NETWORK_TIMEOUT = "Timeout réseau"


class AIKOAnalysis(BaseModel):
    test_name: str
    equipment_id: str | None = None
    category: KOCategory
    root_cause: str
    corrective_action: str
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    source: Literal["llm", "heuristic"] = "heuristic"


class CIRunResponse(BaseModel):
    run_id: str
    bench_id: str
    campaign_name: str
    engine: CIEngine
    mode: Literal["simulator", "gitlab", "jenkins", "github"]
    status: Literal["running", "passed", "failed"]
    logs: str
    junit_xml: str
    summary: JUnitSummary
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ReqIFRequirement(BaseModel):
    spec_object_id: str
    req_id: str
    title: str
    description: str
    verification_status: Literal["Not Run", "Passed", "Failed"] = "Not Run"
    verification_comment: str = ""
    linked_tests: list[str] = Field(default_factory=list)


class CoverageReport(BaseModel):
    total_requirements: int
    covered_requirements: int
    passed_requirements: int
    failed_requirements: int
    not_run_requirements: int
    coverage_rate_pct: float
    pass_rate_pct: float
    requirements: list[ReqIFRequirement] = Field(default_factory=list)


class ReqIFHeaderMeta(BaseModel):
    identifier: str = ""
    title: str = ""
    comment: str = ""
    creation_time: str = ""
    repository_id: str = ""
    source_tool_id: str = ""
    reqif_tool_id: str = ""


class ReqIFDocAsCode(BaseModel):
    schema_version: str = "1.0"
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    document: ReqIFHeaderMeta
    summary: dict[str, float | int] = Field(default_factory=dict)
    requirements: list[ReqIFRequirement] = Field(default_factory=list)


class JiraTicket(BaseModel):
    issue_key: str
    project_key: str = "HIL"
    issue_type: Literal["Bug", "Task"] = "Bug"
    summary: str
    priority: Literal["Highest", "High", "Medium", "Low"] = "High"
    labels: list[str] = Field(default_factory=list)
    environment: str = ""
    description: str = ""
    test_name: str
    equipment_id: str | None = None
    requirement_id: str | None = None
    status: Literal["Draft", "Ready for Jira", "Created (Simulated)"] = "Ready for Jira"
