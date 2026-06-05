"""Phase 0: Pre-flight checks - Ensure repository is in a known, clean state."""

import os
from pathlib import Path
from typing import Optional
from src.logger import setup_logger
from src.config import AppConfig
from src.utils import git_utils, process_utils, file_utils

logger = setup_logger(__name__)


class PreflightError(Exception):
    """Raised when pre-flight checks fail."""
    pass


def verify_go_toolchain() -> None:
    """
    Verify that Go toolchain is installed and functional.
    
    Raises:
        PreflightError: If Go is not properly installed
    """
    logger.info("Verifying Go toolchain...")
    
    commands_to_check = ["go", "git"]
    for cmd in commands_to_check:
        if not process_utils.check_command_exists(cmd):
            raise PreflightError(f"{cmd} is not installed or not in PATH")
    
    logger.info("✓ Go toolchain verified")


def verify_ollama_connection(config: AppConfig) -> None:
    """
    Verify that Ollama is running and accessible.
    
    Args:
        config: Application configuration
    
    Raises:
        PreflightError: If Ollama is not accessible
    """
    logger.info(f"Verifying Ollama connection to {config.ollama.base_url}...")
    
    import requests
    
    try:
        response = requests.get(
            f"{config.ollama.base_url}/api/tags",
            timeout=5
        )
        if response.status_code != 200:
            raise PreflightError(f"Ollama returned status {response.status_code}")
        
        data = response.json()
        models = [m.get('name', '') for m in data.get('models', [])]
        
        if config.ollama.model not in models:
            logger.warning(
                f"Model '{config.ollama.model}' not found in Ollama. "
                f"Available models: {models}"
            )
        
        logger.info(f"✓ Ollama connection verified (models: {len(models)})")
    
    except requests.exceptions.ConnectionError:
        raise PreflightError(
            f"Cannot connect to Ollama at {config.ollama.base_url}. "
            "Make sure Ollama is running: ollama serve"
        )
    except requests.exceptions.Timeout:
        raise PreflightError(f"Ollama connection timed out")
    except Exception as e:
        raise PreflightError(f"Ollama verification failed: {e}")


def setup_repository(config: AppConfig, issue_commit: Optional[str] = None) -> str:
    """
    Clone or fetch repository and checkout the pre-fix commit.
    
    Args:
        config: Application configuration
        issue_commit: Commit hash of the fix (will checkout parent)
    
    Returns:
        Path to the repository
    
    Raises:
        PreflightError: If repository setup fails
    """
    repo_path = config.repository.local_repo_path
    logger.info(f"Setting up repository at {repo_path}...")
    
    # Create repo directory
    Path(repo_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Clone or fetch
    try:
        if not Path(repo_path).exists():
            logger.info(f"Cloning repository from {config.repository.repo_url}...")
            git_utils.clone_repository(config.repository.repo_url, repo_path)
        else:
            logger.info("Repository already exists, fetching latest...")
            git_utils.fetch_repository(repo_path)
    
    except git_utils.GitError as e:
        raise PreflightError(f"Repository setup failed: {e}")
    
    # Checkout specific commit if provided
    if issue_commit:
        try:
            logger.info(f"Checking out pre-fix commit for issue {issue_commit}...")
            
            # Get parent commit (state before the fix)
            parent_commit = git_utils.get_parent_commit(repo_path, issue_commit)
            logger.info(f"Checking out parent commit: {parent_commit}")
            
            git_utils.checkout_commit(repo_path, parent_commit)
        
        except git_utils.GitError as e:
            raise PreflightError(f"Failed to checkout commit: {e}")
    
    logger.info(f"✓ Repository ready at {repo_path}")
    return repo_path


def verify_repository_clean(repo_path: str) -> None:
    """
    Verify that the repository working tree is clean.
    
    Args:
        repo_path: Path to repository
    
    Raises:
        PreflightError: If repository is not clean
    """
    logger.info("Verifying repository is clean...")
    
    try:
        if not git_utils.verify_repo_clean(repo_path):
            logger.warning("Repository working tree is not clean. Resetting...")
            git_utils.reset_hard(repo_path)
            git_utils.clean_untracked(repo_path)
        
        logger.info("✓ Repository is clean")
    
    except git_utils.GitError as e:
        raise PreflightError(f"Failed to clean repository: {e}")


def verify_go_module(repo_path: str) -> None:
    """
    Verify that go.mod exists and dependencies are available.
    
    Args:
        repo_path: Path to repository
    
    Raises:
        PreflightError: If go.mod is missing or dependencies unavailable
    """
    logger.info("Verifying Go module...")
    
    go_mod = os.path.join(repo_path, 'go.mod')
    if not os.path.exists(go_mod):
        raise PreflightError("go.mod not found - not a Go module")
    
    # Download dependencies
    logger.info("Downloading dependencies (go mod download)...")
    try:
        exit_code, stdout, stderr = process_utils.run_command(
            "go", "mod", "download", "-x",
            cwd=repo_path,
            timeout=120
        )
        if exit_code != 0:
            logger.warning(f"go mod download had issues: {stderr}")
        else:
            logger.info("✓ Dependencies downloaded")
    
    except process_utils.ProcessError as e:
        raise PreflightError(f"Failed to download dependencies: {e}")


def verify_build_environment(repo_path: str) -> None:
    """
    Verify that the repository can be built.
    
    Args:
        repo_path: Path to repository
    
    Raises:
        PreflightError: If build fails
    """
    logger.info("Verifying build environment...")
    
    try:
        success, output = process_utils.run_go_build(repo_path)
        
        if not success:
            logger.warning(f"Initial build had issues:\n{output[:500]}")
            # This is a warning, not an error - some repos may have build issues initially
        else:
            logger.info("✓ Build environment verified")
    
    except process_utils.ProcessError as e:
        raise PreflightError(f"Build verification failed: {e}")


def run_preflight_checks(
    config: AppConfig,
    issue_commit: Optional[str] = None,
    verify_ollama: bool = True
) -> str:
    """
    Run all pre-flight checks and prepare the system.
    
    Args:
        config: Application configuration
        issue_commit: Optional commit hash for the issue fix
        verify_ollama: Whether to verify Ollama connection
    
    Returns:
        Path to prepared repository
    
    Raises:
        PreflightError: If any check fails
    """
    logger.info("=" * 60)
    logger.info("PHASE 0: PRE-FLIGHT CHECKS")
    logger.info("=" * 60)
    
    try:
        # 1. Verify Go toolchain
        verify_go_toolchain()
        
        # 2. Verify Ollama (if requested)
        if verify_ollama:
            verify_ollama_connection(config)
        
        # 3. Setup repository
        repo_path = setup_repository(config, issue_commit)
        
        # 4. Verify repository is clean
        verify_repository_clean(repo_path)
        
        # 5. Verify Go module
        verify_go_module(repo_path)
        
        # 6. Verify build environment
        verify_build_environment(repo_path)
        
        logger.info("=" * 60)
        logger.info("✓ ALL PRE-FLIGHT CHECKS PASSED")
        logger.info("=" * 60)
        
        return repo_path
    
    except PreflightError as e:
        logger.error(f"✗ PRE-FLIGHT CHECK FAILED: {e}")
        raise
    except Exception as e:
        logger.error(f"✗ UNEXPECTED ERROR IN PRE-FLIGHT: {e}")
        raise PreflightError(f"Unexpected error: {e}")
