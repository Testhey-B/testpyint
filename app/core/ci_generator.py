"""Dynamic CI-as-Code generator for GitLab CI (.gitlab-ci.yml) and Jenkins (Jenkinsfile)."""

import re
import yaml

from app.models.schemas import BenchConfig, CIEngine, CIGeneratedPipeline


def _sanitize_env_key(equipment_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", equipment_id).upper().strip("_")


def build_bench_env_vars(bench: BenchConfig, campaign_name: str) -> dict[str, str]:
    """Extract hardware environment variables from a bench configuration."""
    env_vars: dict[str, str] = {
        "HIL_BENCH_ID": bench.bench_id,
        "HIL_BENCH_LOCATION": bench.location,
        "HIL_CAMPAIGN_NAME": campaign_name,
        "HIL_EQUIPMENT_COUNT": str(len(bench.equipments)),
    }
    for eq in bench.equipments:
        prefix = f"HIL_EQ_{_sanitize_env_key(eq.id)}"
        env_vars[f"{prefix}_IP"] = eq.ip_address
        env_vars[f"{prefix}_TYPE"] = eq.type.value
        env_vars[f"{prefix}_SERIAL"] = eq.serial_number
        env_vars[f"{prefix}_FW"] = eq.firmware_version
        for spec_key in ("scpi_port", "diag_port", "port", "modbus_port"):
            if spec_key in eq.specs:
                env_vars[f"{prefix}_PORT"] = str(eq.specs[spec_key])
                break
    return env_vars


def generate_gitlab_ci(
    bench: BenchConfig,
    campaign_name: str = "HIL_Powertrain_Regression",
    runner_tags: list[str] | None = None,
) -> CIGeneratedPipeline:
    """Generate a valid .gitlab-ci.yml injecting hardware bench variables and runner tags."""
    tags = runner_tags or ["hil-bench", bench.bench_id.lower()]
    env_vars = build_bench_env_vars(bench, campaign_name)

    pipeline_dict = {
        "stages": ["prepare", "flash", "test", "report"],
        "variables": env_vars,
        "default": {
            "tags": tags,
        },
        "hil_bench_healthcheck": {
            "stage": "prepare",
            "script": [
                'echo "Checking HIL Bench $HIL_BENCH_ID at $HIL_BENCH_LOCATION"',
                "python -m hil_runner.healthcheck --bench $HIL_BENCH_ID",
            ],
        },
        "hil_ecu_flash": {
            "stage": "flash",
            "script": [
                'echo "Flashing target ECU for campaign $HIL_CAMPAIGN_NAME"',
                "python -m hil_runner.flash --bench $HIL_BENCH_ID",
            ],
        },
        "hil_campaign_execution": {
            "stage": "test",
            "script": [
                'echo "Running HIL campaign $HIL_CAMPAIGN_NAME on $HIL_BENCH_ID"',
                "pytest campaigns/$HIL_CAMPAIGN_NAME --junitxml=junit_results.xml -v",
            ],
            "artifacts": {
                "when": "always",
                "reports": {"junit": "junit_results.xml"},
                "paths": ["junit_results.xml", "hil_execution.log"],
            },
        },
        "polarion_reqif_sync": {
            "stage": "report",
            "when": "always",
            "script": [
                "python -m hil_runner.polarion_sync --junit junit_results.xml --bench $HIL_BENCH_ID",
            ],
        },
    }

    content = yaml.safe_dump(pipeline_dict, sort_keys=False, allow_unicode=True, default_flow_style=False)
    return CIGeneratedPipeline(
        engine=CIEngine.GITLAB,
        filename=".gitlab-ci.yml",
        content=content,
        env_vars=env_vars,
    )


def generate_jenkinsfile(
    bench: BenchConfig,
    campaign_name: str = "HIL_Powertrain_Regression",
    runner_tags: list[str] | None = None,
) -> CIGeneratedPipeline:
    """Generate a Declarative Pipeline Jenkinsfile with equivalent bench hardware parameters."""
    agent_label = (runner_tags[0] if runner_tags else "hil-bench")
    env_vars = build_bench_env_vars(bench, campaign_name)
    env_lines = "\n".join(f"        {k} = '{v}'" for k, v in env_vars.items())

    content = f"""pipeline {{
    agent {{ label '{agent_label}' }}

    environment {{
{env_lines}
    }}

    stages {{
        stage('Prepare & Healthcheck') {{
            steps {{
                echo "Checking HIL Bench ${{env.HIL_BENCH_ID}} at ${{env.HIL_BENCH_LOCATION}}"
                sh 'python -m hil_runner.healthcheck --bench $HIL_BENCH_ID'
            }}
        }}
        stage('Flash Target ECU') {{
            steps {{
                echo "Flashing target ECU for campaign ${{env.HIL_CAMPAIGN_NAME}}"
                sh 'python -m hil_runner.flash --bench $HIL_BENCH_ID'
            }}
        }}
        stage('Run HIL Campaign') {{
            steps {{
                echo "Running HIL campaign ${{env.HIL_CAMPAIGN_NAME}} on ${{env.HIL_BENCH_ID}}"
                sh 'pytest campaigns/$HIL_CAMPAIGN_NAME --junitxml=junit_results.xml -v'
            }}
        }}
    }}

    post {{
        always {{
            junit 'junit_results.xml'
            archiveArtifacts artifacts: 'junit_results.xml,hil_execution.log', allowEmptyArchive: true
            sh 'python -m hil_runner.polarion_sync --junit junit_results.xml --bench $HIL_BENCH_ID'
        }}
    }}
}}
"""
    return CIGeneratedPipeline(
        engine=CIEngine.JENKINS,
        filename="Jenkinsfile",
        content=content,
        env_vars=env_vars,
    )


def generate_github_actions(
    bench: BenchConfig,
    campaign_name: str = "HIL_Powertrain_Regression",
    runner_tags: list[str] | None = None,
) -> CIGeneratedPipeline:
    """Generate a GitHub Actions workflow (.github/workflows/hil-ci.yml) with bench hardware variables."""
    runs_on = runner_tags if runner_tags else ["self-hosted", "hil-bench"]
    env_vars = build_bench_env_vars(bench, campaign_name)

    workflow_dict = {
        "name": f"HIL Validation - {bench.bench_id}",
        "on": {
            "push": {"branches": ["main"]},
            "workflow_dispatch": None,
        },
        "env": env_vars,
        "jobs": {
            "hil-validation": {
                "runs-on": runs_on,
                "steps": [
                    {"uses": "actions/checkout@v4"},
                    {
                        "name": "Setup Python 3.14",
                        "uses": "actions/setup-python@v5",
                        "with": {"python-version": "3.14"},
                    },
                    {
                        "name": "HIL Bench Healthcheck",
                        "run": "python -m hil_runner.healthcheck --bench $HIL_BENCH_ID",
                    },
                    {
                        "name": "Run HIL Campaign",
                        "run": "pytest campaigns/$HIL_CAMPAIGN_NAME --junitxml=junit_results.xml -v",
                    },
                    {
                        "name": "Upload JUnit Results",
                        "if": "always()",
                        "uses": "actions/upload-artifact@v4",
                        "with": {"name": "junit-results", "path": "junit_results.xml"},
                    },
                ],
            }
        },
    }

    content = yaml.safe_dump(workflow_dict, sort_keys=False, allow_unicode=True, default_flow_style=False)
    return CIGeneratedPipeline(
        engine=CIEngine.GITHUB,
        filename=".github/workflows/hil-ci.yml",
        content=content,
        env_vars=env_vars,
    )


def generate_pipeline(
    bench: BenchConfig,
    engine: CIEngine,
    campaign_name: str = "HIL_Powertrain_Regression",
    runner_tags: list[str] | None = None,
) -> CIGeneratedPipeline:
    """Dispatch pipeline generation to GitLab CI, Jenkins, or GitHub Actions."""
    if engine == CIEngine.GITLAB:
        return generate_gitlab_ci(bench, campaign_name=campaign_name, runner_tags=runner_tags)
    if engine == CIEngine.GITHUB:
        return generate_github_actions(bench, campaign_name=campaign_name, runner_tags=runner_tags)
    return generate_jenkinsfile(bench, campaign_name=campaign_name, runner_tags=runner_tags)
