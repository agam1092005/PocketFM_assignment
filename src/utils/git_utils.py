"""Git utilities for repository management."""

import subprocess
import os
from pathlib import Path
from typing import Optional, Tuple
from src.logger import setup_logger

logger = setup_logger(__name__)


class GitError(Exception):
    """Raised when a git operation fails."""
    pass


def run_git_command(repo_path: str, *args: str) -> str:
    """
    Execute a git command in the specified repository.
    
    Args:
        repo_path: Path to git repository
        *args: Git command arguments (e.g., 'status', 'diff')
    
    Returns:
        Command output
    
    Raises:
        GitError: If command fails
    """
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode != 0:
            raise GitError(f"Git command failed: {' '.join(args)}\n{result.stderr}")
        return result.stdout.rstrip('\n')
    except subprocess.TimeoutExpired:
        raise GitError(f"Git command timed out: {' '.join(args)}")
    except FileNotFoundError:
        raise GitError("Git is not installed or not in PATH")


def clone_repository(repo_url: str, target_path: str) -> None:
    """
    Clone a git repository.
    
    Args:
        repo_url: Repository URL
        target_path: Target directory
    
    Raises:
        GitError: If clone fails
    """
    logger.info(f"Cloning {repo_url} to {target_path}...")
    
    # Check if target already exists
    if Path(target_path).exists():
        logger.warning(f"{target_path} already exists, skipping clone")
        return
    
    try:
        subprocess.run(
            ["git", "clone", repo_url, target_path],
            capture_output=True,
            text=True,
            timeout=120
        )
        logger.info(f"Successfully cloned {repo_url}")
    except subprocess.TimeoutExpired:
        raise GitError(f"Clone timed out for {repo_url}")
    except FileNotFoundError:
        raise GitError("Git is not installed")


def fetch_repository(repo_path: str) -> None:
    """
    Fetch latest changes from remote.
    
    Args:
        repo_path: Path to repository
    
    Raises:
        GitError: If fetch fails
    """
    logger.info(f"Fetching latest changes for {repo_path}...")
    run_git_command(repo_path, "fetch", "origin")
    logger.info("Fetch complete")


def get_commit_hash(repo_path: str, ref: str = "HEAD") -> str:
    """
    Get full commit hash for a ref.
    
    Args:
        repo_path: Path to repository
        ref: Git reference (branch, tag, commit hash)
    
    Returns:
        Full commit hash
    
    Raises:
        GitError: If ref not found
    """
    return run_git_command(repo_path, "rev-parse", ref)


def checkout_commit(repo_path: str, commit_hash: str) -> None:
    """
    Checkout a specific commit.
    
    Args:
        repo_path: Path to repository
        commit_hash: Commit hash or ref
    
    Raises:
        GitError: If checkout fails
    """
    logger.info(f"Checking out {commit_hash}...")
    run_git_command(repo_path, "checkout", commit_hash)
    logger.info(f"Checked out {commit_hash}")


def get_parent_commit(repo_path: str, commit_hash: str) -> str:
    """
    Get the parent commit of a given commit.
    
    Args:
        repo_path: Path to repository
        commit_hash: Commit hash
    
    Returns:
        Parent commit hash
    
    Raises:
        GitError: If commit not found
    """
    return run_git_command(repo_path, "rev-parse", f"{commit_hash}^")


def reset_hard(repo_path: str) -> None:
    """
    Reset repository to HEAD (discard all changes).
    
    Args:
        repo_path: Path to repository
    
    Raises:
        GitError: If reset fails
    """
    logger.info("Resetting repository to HEAD...")
    run_git_command(repo_path, "reset", "--hard", "HEAD")
    logger.info("Repository reset")


def clean_untracked(repo_path: str) -> None:
    """
    Remove all untracked files.
    
    Args:
        repo_path: Path to repository
    
    Raises:
        GitError: If clean fails
    """
    logger.info("Cleaning untracked files...")
    run_git_command(repo_path, "clean", "-fd")
    logger.info("Cleanup complete")


def get_status(repo_path: str) -> str:
    """
    Get git status output.
    
    Args:
        repo_path: Path to repository
    
    Returns:
        Status output
    """
    return run_git_command(repo_path, "status", "--porcelain")


def get_diff(repo_path: str, ref1: str = "HEAD", ref2: Optional[str] = None) -> str:
    """
    Get git diff between refs.
    
    Args:
        repo_path: Path to repository
        ref1: First reference (default: HEAD)
        ref2: Second reference (default: None, meaning working tree)
    
    Returns:
        Diff output
    """
    if ref2:
        return run_git_command(repo_path, "diff", ref1, ref2)
    else:
        return run_git_command(repo_path, "diff", ref1)


def get_modified_files(repo_path: str) -> list:
    """
    Get list of modified files in working tree.
    
    Args:
        repo_path: Path to repository
    
    Returns:
        List of modified file paths
    """
    status = get_status(repo_path)
    modified_files = []
    for line in status.split('\n'):
        if line and len(line) >= 3:
            # Status is first 2 chars, filename is rest
            status_code = line[:2]
            filename = line[3:]
            # M = modified, A = added, D = deleted, R = renamed
            if any(c in status_code for c in ('M', 'A', 'D', 'R')):
                modified_files.append(filename)
    return modified_files


def verify_repo_clean(repo_path: str) -> bool:
    """
    Check if repository working tree is clean.
    
    Args:
        repo_path: Path to repository
    
    Returns:
        True if clean, False otherwise
    """
    status = get_status(repo_path)
    return len(status.strip()) == 0


def is_git_repository(repo_path: str) -> bool:
    """
    Check if a path is a git repository.
    
    Args:
        repo_path: Path to check
    
    Returns:
        True if valid git repo, False otherwise
    """
    try:
        run_git_command(repo_path, "rev-parse", "--git-dir")
        return True
    except GitError:
        return False
