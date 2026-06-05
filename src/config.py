"""Configuration management for Agentic AIContributor."""

import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv


# Load environment variables from .env file
load_dotenv()


@dataclass
class OllamaConfig:
    """Ollama API configuration."""
    base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    model: str = os.getenv("OLLAMA_MODEL", "mistral")
    temperature: float = float(os.getenv("OLLAMA_TEMPERATURE", "0.3"))
    max_tokens: int = int(os.getenv("OLLAMA_MAX_TOKENS", "2000"))


@dataclass
class RepositoryConfig:
    """Repository configuration."""
    repo_url: str = os.getenv("REPO_URL", "https://github.com/gin-gonic/gin")
    local_repo_path: str = os.getenv("LOCAL_REPO_PATH", "./repos/gin")
    work_dir: str = os.getenv("WORK_DIR", "./work")


@dataclass
class SystemConfig:
    """System-wide configuration."""
    max_retries: int = int(os.getenv("MAX_RETRIES", "3"))
    max_syntax_retries: int = int(os.getenv("MAX_SYNTAX_RETRIES", "1"))
    context_budget_tokens: int = int(os.getenv("CONTEXT_BUDGET_TOKENS", "6000"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    log_dir: str = os.getenv("LOG_DIR", "./logs")


@dataclass
class AppConfig:
    """Application configuration container."""
    ollama: OllamaConfig
    repository: RepositoryConfig
    system: SystemConfig

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Load configuration from environment variables."""
        return cls(
            ollama=OllamaConfig(),
            repository=RepositoryConfig(),
            system=SystemConfig(),
        )

    def validate(self) -> None:
        """Validate configuration."""
        # Ensure required directories exist
        Path(self.system.log_dir).mkdir(parents=True, exist_ok=True)
        Path(self.repository.work_dir).mkdir(parents=True, exist_ok=True)

        # Validate Ollama URL
        if not self.ollama.base_url.startswith(("http://", "https://")):
            raise ValueError(f"Invalid Ollama URL: {self.ollama.base_url}")

        # Validate numeric values
        if self.system.max_retries < 1:
            raise ValueError("max_retries must be >= 1")
        if self.system.max_syntax_retries < 1:
            raise ValueError("max_syntax_retries must be >= 1")


# Global configuration instance
config = AppConfig.from_env()
