"""Tests for Phase 5: Finalization."""

import pytest
import json
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

from src.phases.phase5_finalization import (
    run_finalization_phase,
    save_artifact,
    generate_pr_summary,
    parse_diff_stats,
    extract_modified_files,
    FinalizationPhaseError,
)
from src.models.data_structures import FinalArtifact, PRSummary, VerificationResult


class TestParseDiffStats:
    """Tests for parse_diff_stats function."""
    
    def test_parse_diff_stats_basic(self):
        """Test basic diff parsing."""
        diff = """diff --git a/handler.go b/handler.go
index abc123..def456 100644
--- a/handler.go
+++ b/handler.go
@@ -10,3 +10,5 @@
 func Handler() {
+    fmt.Println("fixed")
+    return
 }
"""
        files, added, removed = parse_diff_stats(diff)
        
        assert files == 1
        assert added == 2
        assert removed == 0
    
    def test_parse_diff_stats_multiple_files(self):
        """Test diff parsing with multiple files."""
        diff = """diff --git a/file1.go b/file1.go
+line added
-line removed

diff --git a/file2.go b/file2.go
+another line
"""
        files, added, removed = parse_diff_stats(diff)
        
        assert files == 2
        assert added == 2
        assert removed == 1
    
    def test_parse_diff_stats_empty(self):
        """Test parsing empty diff."""
        diff = ""
        files, added, removed = parse_diff_stats(diff)
        
        assert files == 0
        assert added == 0
        assert removed == 0


class TestExtractModifiedFiles:
    """Tests for extract_modified_files function."""
    
    def test_extract_modified_files_single(self):
        """Test extracting single modified file."""
        diff = "diff --git a/handler.go b/handler.go\nindex abc..def\n"
        
        files = extract_modified_files(diff)
        
        assert files == ["handler.go"]
    
    def test_extract_modified_files_multiple(self):
        """Test extracting multiple modified files."""
        diff = """diff --git a/handler.go b/handler.go
diff --git a/middleware/logger.go b/middleware/logger.go
diff --git a/utils/helpers.go b/utils/helpers.go
"""
        files = extract_modified_files(diff)
        
        assert len(files) == 3
        assert "handler.go" in files
        assert "middleware/logger.go" in files
        assert "utils/helpers.go" in files
    
    def test_extract_modified_files_empty(self):
        """Test extracting files from empty diff."""
        diff = ""
        
        files = extract_modified_files(diff)
        
        assert files == []


class TestGeneratePRSummary:
    """Tests for generate_pr_summary function."""
    
    def test_generate_pr_summary_fallback(self):
        """Test PR summary generation without Ollama (fallback)."""
        summary = generate_pr_summary(
            issue_title="Fix panic on nil handler",
            issue_description="The system crashes when handler is nil",
            diff="diff --git a/handler.go b/handler.go\n+fix\n",
            files_modified=["handler.go", "middleware.go"],
            use_ollama=False
        )
        
        assert isinstance(summary, PRSummary)
        assert len(summary.title) <= 72
        assert summary.title.startswith("Fix:")
        assert len(summary.body) > 0
        assert summary.files_changed == 2
    
    def test_generate_pr_summary_title_truncation(self):
        """Test that PR title is truncated to 72 chars."""
        long_title = "This is a very long issue title that needs to be truncated to fit the PR title character limit"
        
        summary = generate_pr_summary(
            issue_title=long_title,
            issue_description="Description",
            diff="",
            files_modified=["file.go"],
            use_ollama=False
        )
        
        assert len(summary.title) <= 72
    
    @patch('src.phases.phase5_finalization.OllamaClient')
    def test_generate_pr_summary_with_ollama(self, mock_ollama):
        """Test PR summary generation with Ollama."""
        mock_client = MagicMock()
        mock_client.generate.return_value = """
TITLE: Fix: Handle nil pointer in request validation
BODY: This PR adds a nil check to prevent panics when handlers are nil.
"""
        mock_ollama.return_value = mock_client
        
        summary = generate_pr_summary(
            issue_title="Fix panic on nil handler",
            issue_description="System crashes when handler is nil",
            diff="diff --git a/handler.go b/handler.go\n",
            files_modified=["handler.go"],
            use_ollama=True
        )
        
        assert isinstance(summary, PRSummary)
        assert "nil" in summary.title.lower() or "Fix" in summary.title
        assert len(summary.title) <= 72
    
    @patch('src.phases.phase5_finalization.OllamaClient')
    def test_generate_pr_summary_ollama_fallback(self, mock_ollama):
        """Test fallback when Ollama fails."""
        mock_client = MagicMock()
        mock_client.generate.side_effect = Exception("Ollama unavailable")
        mock_ollama.return_value = mock_client
        
        summary = generate_pr_summary(
            issue_title="Fix panic on nil handler",
            issue_description="System crashes",
            diff="",
            files_modified=["handler.go"],
            use_ollama=True
        )
        
        assert isinstance(summary, PRSummary)
        assert len(summary.title) <= 72


class TestSaveArtifact:
    """Tests for save_artifact function."""
    
    def test_save_artifact_basic(self, tmp_path):
        """Test saving artifact to JSON file."""
        artifact = FinalArtifact(
            issue_id="123",
            status="success",
            files_modified=["handler.go"],
            diff="diff content",
            pr_summary=PRSummary(
                title="Fix: Handler issue",
                body="Fixed the handler",
                files_changed=1,
                lines_added=5,
                lines_removed=2
            )
        )
        
        output_file = tmp_path / "artifact.json"
        save_artifact(artifact, str(output_file), "/tmp/repo")
        
        assert output_file.exists()
        
        with open(output_file) as f:
            data = json.load(f)
        
        assert data["issue_id"] == "123"
        assert data["status"] == "success"
        assert data["pr_summary"]["title"] == "Fix: Handler issue"
    
    def test_save_artifact_without_pr_summary(self, tmp_path):
        """Test saving artifact without PR summary."""
        artifact = FinalArtifact(
            issue_id="456",
            status="partial",
            files_modified=["file1.go"],
            diff="partial fix"
        )
        
        output_file = tmp_path / "artifact.json"
        save_artifact(artifact, str(output_file), "/tmp/repo")
        
        with open(output_file) as f:
            data = json.load(f)
        
        assert data["pr_summary"] is None
        assert data["status"] == "partial"
    
    def test_save_artifact_with_verification(self, tmp_path):
        """Test saving artifact with verification result."""
        verification = VerificationResult(
            passed=True,
            syntax_ok=True,
            tests_ok=True,
            retry_count=1
        )
        
        artifact = FinalArtifact(
            issue_id="789",
            status="success",
            files_modified=["handler.go"],
            diff="diff",
            verification=verification
        )
        
        output_file = tmp_path / "artifact.json"
        save_artifact(artifact, str(output_file), "/tmp/repo")
        
        with open(output_file) as f:
            data = json.load(f)
        
        assert data["verification"]["passed"] is True
        assert data["verification"]["syntax_ok"] is True
        assert data["verification"]["retry_count"] == 1
    
    def test_save_artifact_creates_directory(self, tmp_path):
        """Test that save_artifact creates output directory if needed."""
        artifact = FinalArtifact(
            issue_id="999",
            status="success",
            files_modified=[],
            diff=""
        )
        
        output_file = tmp_path / "deep" / "nested" / "dir" / "artifact.json"
        save_artifact(artifact, str(output_file), "/tmp/repo")
        
        assert output_file.exists()


class TestRunFinalizationPhase:
    """Tests for run_finalization_phase function."""
    
    @patch('src.phases.phase5_finalization.git_utils')
    @patch('src.phases.phase5_finalization.generate_pr_summary')
    def test_run_finalization_success(self, mock_gen_pr, mock_git):
        """Test successful finalization."""
        mock_git.get_diff.return_value = "diff --git a/handler.go b/handler.go\n"
        
        mock_pr = PRSummary(
            title="Fix: Handler issue",
            body="Fixed the handler",
            files_changed=1,
            lines_added=3,
            lines_removed=1
        )
        mock_gen_pr.return_value = mock_pr
        
        verification = VerificationResult(
            passed=True,
            syntax_ok=True,
            tests_ok=True
        )
        
        artifact = run_finalization_phase(
            repo_path="/tmp/repo",
            issue_id="123",
            issue_title="Fix panic on nil handler",
            issue_description="System crashes",
            verification=verification,
            use_ollama=False
        )
        
        assert artifact.status == "success"
        assert artifact.issue_id == "123"
        assert artifact.pr_summary is not None
    
    @patch('src.phases.phase5_finalization.git_utils')
    @patch('src.phases.phase5_finalization.generate_pr_summary')
    def test_run_finalization_partial(self, mock_gen_pr, mock_git):
        """Test finalization with partial fix."""
        mock_git.get_diff.return_value = "diff --git a/file.go b/file.go\n"
        
        mock_pr = PRSummary(
            title="Fix: Partial fix",
            body="Partially fixed",
            files_changed=1,
            lines_added=2,
            lines_removed=0
        )
        mock_gen_pr.return_value = mock_pr
        
        # No verification (failed or not run)
        artifact = run_finalization_phase(
            repo_path="/tmp/repo",
            issue_id="456",
            issue_title="Attempt at fix",
            issue_description="Try to fix",
            verification=None,
            use_ollama=False
        )
        
        assert artifact.status == "partial"
    
    @patch('src.phases.phase5_finalization.git_utils')
    def test_run_finalization_no_diff(self, mock_git):
        """Test finalization when no diff available."""
        mock_git.get_diff.side_effect = Exception("Git error")
        
        artifact = run_finalization_phase(
            repo_path="/tmp/repo",
            issue_id="789",
            issue_title="Failed fix",
            issue_description="Could not fix",
            verification=None,
            use_ollama=False
        )
        
        assert artifact.status == "failed"
        assert artifact.diff == ""
    
    @patch('src.phases.phase5_finalization.git_utils')
    def test_run_finalization_extracts_files(self, mock_git):
        """Test that finalization extracts modified files."""
        mock_git.get_diff.return_value = """diff --git a/handler.go b/handler.go
diff --git a/middleware.go b/middleware.go
"""
        
        artifact = run_finalization_phase(
            repo_path="/tmp/repo",
            issue_id="999",
            issue_title="Fix",
            issue_description="Test",
            verification=None,
            use_ollama=False
        )
        
        assert len(artifact.files_modified) == 2
        assert "handler.go" in artifact.files_modified
        assert "middleware.go" in artifact.files_modified


class TestIntegration:
    """Integration tests for Phase 5."""
    
    @patch('src.phases.phase5_finalization.git_utils')
    @patch('src.phases.phase5_finalization.OllamaClient')
    def test_full_finalization_flow(self, mock_ollama_class, mock_git):
        """Test complete finalization flow."""
        # Setup mocks
        mock_git.get_diff.return_value = """diff --git a/handler.go b/handler.go
+    fmt.Println("fixed")
"""
        
        mock_ollama = MagicMock()
        mock_ollama.generate.return_value = """
TITLE: Fix: Handler nil pointer panic
BODY: Adds nil check to prevent panic in request handler
"""
        mock_ollama_class.return_value = mock_ollama
        
        verification = VerificationResult(
            passed=True,
            syntax_ok=True,
            tests_ok=True,
            retry_count=0
        )
        
        # Run finalization
        artifact = run_finalization_phase(
            repo_path="/tmp/repo",
            issue_id="issue-123",
            issue_title="Handler crashes on nil",
            issue_description="When handler is nil, system panics",
            verification=verification,
            use_ollama=True
        )
        
        # Verify artifact
        assert artifact.issue_id == "issue-123"
        assert artifact.status == "success"
        assert len(artifact.files_modified) == 1
        assert artifact.pr_summary is not None
        assert artifact.verification is not None
        assert artifact.verification.passed is True

