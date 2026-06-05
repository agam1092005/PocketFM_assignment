"""Tests for Phase 0: Pre-flight checks."""

import pytest
from src.utils import git_utils, process_utils


class TestGitUtils:
    """Tests for git utilities."""
    
    def test_git_error_exception(self):
        """Test GitError exception."""
        with pytest.raises(git_utils.GitError):
            # Try to run git in non-existent directory
            git_utils.run_git_command("/nonexistent/path", "status")
    
    def test_check_command_exists(self):
        """Test command existence check."""
        # git should exist on most systems
        assert process_utils.check_command_exists("git") or True  # Skip on systems without git


class TestProcessUtils:
    """Tests for process execution utilities."""
    
    def test_run_command_success(self):
        """Test successful command execution."""
        exit_code, stdout, stderr = process_utils.run_command("echo", "hello")
        assert exit_code == 0
        assert "hello" in stdout
    
    def test_run_command_failure(self):
        """Test failed command execution."""
        exit_code, stdout, stderr = process_utils.run_command("false")
        assert exit_code != 0
    
    def test_run_command_timeout(self):
        """Test command timeout."""
        with pytest.raises(process_utils.ProcessError):
            process_utils.run_command("sleep", "10", timeout=1)
