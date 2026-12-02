"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for HIL-Twin & Polarion ALM POC."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "HIL-Twin & Polarion ALM POC"
    app_host: str = "0.0.0.0"
    app_port: int = 8080
    database_url: str = "sqlite:///./data/hil_twin.db"
    log_level: str = "INFO"

    # OpenAI-compatible LLM settings
    openai_api_key: str = ""
    openai_base_url: str = "http://localhost:11434/v1"
    openai_model: str = "llama3.1"

    # GitLab CI settings
    gitlab_url: str = ""
    gitlab_token: str = ""
    gitlab_project_id: str = ""

    # Jenkins settings
    jenkins_url: str = ""
    jenkins_user: str = ""
    jenkins_token: str = ""
    jenkins_job_name: str = "hil-bench-validation"

    # GitHub Actions settings
    github_token: str = ""
    github_owner: str = ""
    github_repo: str = ""
    github_workflow_id: str = "ci.yml"

    # Siemens Polarion ALM settings
    polarion_url: str = ""
    polarion_token: str = ""
    polarion_project_id: str = "HIL_ECU_VALIDATION"

    @property
    def has_llm(self) -> bool:
        return bool(self.openai_api_key.strip())

    @property
    def has_gitlab(self) -> bool:
        return bool(self.gitlab_url.strip() and self.gitlab_token.strip() and self.gitlab_project_id.strip())

    @property
    def has_jenkins(self) -> bool:
        return bool(self.jenkins_url.strip() and self.jenkins_token.strip())

    @property
    def has_github(self) -> bool:
        return bool(self.github_token.strip() and self.github_owner.strip() and self.github_repo.strip())

    @property
    def has_polarion(self) -> bool:
        return bool(self.polarion_url.strip() and self.polarion_token.strip())

    @property
    def base_dir(self) -> Path:
        return Path(__file__).resolve().parent.parent


@lru_cache
def get_settings() -> Settings:
    return Settings()
