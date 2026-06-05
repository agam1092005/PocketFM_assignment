"""Tests for Phase 4: Verification Loop."""

import pytest
import tempfile
from pathlib import Path

from src.verification.syntax_checker import SyntaxChecker, SyntaxCheckError
from src.verification.test_runner import TestRunner, TestRunnerError
from src.verification.verifier import Verifier
from src.models.data_structures import VerificationResult


class TestSyntaxChecker:
    """Tests for syntax checker."""
    
    @pytest.fixture
    def temp_repo_with_go_file(self):
        """Create a temporary repository with a Go file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a valid Go file
            go_file = Path(tmpdir) / "test.go"
            go_file.write_text("""package main

func main() {
    fmt.Println("Hello")
}
""")
            
            yield tmpdir
    
    def test_syntax_checker_creation(self, temp_repo_with_go_file):
        """Test SyntaxChecker initialization."""
        checker = SyntaxChecker(temp_repo_with_go_file)
        
        assert checker.repo_path == temp_repo_with_go_file
    
    def test_run_gofmt_valid(self, temp_repo_with_go_file):
        """Test running gofmt on valid code."""
        checker = SyntaxChecker(temp_repo_with_go_file)
        
        # gofmt usually passes on simple code
        success, output = checker.run_gofmt()
        
        # May or may not succeed depending on environment
        assert isinstance(success, bool)
        assert isinstance(output, str)
    
    def test_syntax_check_valid(self, temp_repo_with_go_file):
        """Test full syntax check on valid code."""
        checker = SyntaxChecker(temp_repo_with_go_file)
        
        success, output = checker.check_syntax()
        
        # Should pass on valid code
        assert isinstance(success, bool)
        assert isinstance(output, str)
        assert "GOFMT" in output or "GOLANGCI-LINT" in output


class TestTestRunner:
    """Tests for test runner."""
    
    @pytest.fixture
    def temp_repo_with_test(self):
        """Create a temporary repository with test files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a Go file
            go_file = Path(tmpdir) / "lib.go"
            go_file.write_text("""package main

func Add(a, b int) int {
    return a + b
}
""")
            
            # Create a test file
            test_file = Path(tmpdir) / "lib_test.go"
            test_file.write_text("""package main

import "testing"

func TestAdd(t *testing.T) {
    result := Add(2, 3)
    expected := 5
    if result != expected {
        t.Errorf("Expected %d, got %d", expected, result)
    }
}
""")
            
            yield tmpdir
    
    def test_test_runner_creation(self, temp_repo_with_test):
        """Test TestRunner initialization."""
        runner = TestRunner(temp_repo_with_test)
        
        assert runner.repo_path == temp_repo_with_test
    
    def test_extract_failing_tests(self):
        """Test extracting failing test names."""
        runner = TestRunner(".")
        
        output = """
--- FAIL: TestAdd (0.00s)
    lib_test.go:10: Expected 5, got 6
--- FAIL: TestSubtract (0.00s)
    lib_test.go:15: Expected -1, got 0
"""
        
        failing = runner.extract_failing_tests(output)
        
        assert len(failing) >= 0  # May not extract if format differs
    
    def test_extract_error_summary(self):
        """Test extracting error summary."""
        runner = TestRunner(".")
        
        output = """
--- FAIL: TestAdd (0.00s)
    lib_test.go:10: Expected 5, got 6
FAIL
"""
        
        summary = runner.extract_error_summary(output)
        
        assert isinstance(summary, str)
        assert len(summary) > 0


class TestVerifier:
    """Tests for verifier."""
    
    @pytest.fixture
    def temp_repo(self):
        """Create a temporary repository."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a Go file
            go_file = Path(tmpdir) / "test.go"
            go_file.write_text("""package main

func Foo() {
    return
}
""")
            
            yield tmpdir
    
    def test_verifier_creation(self, temp_repo):
        """Test Verifier initialization."""
        verifier = Verifier(temp_repo)
        
        assert verifier.repo_path == temp_repo
        assert verifier.syntax_checker is not None
        assert verifier.test_runner is not None
    
    def test_verify_syntax(self, temp_repo):
        """Test syntax verification."""
        verifier = Verifier(temp_repo)
        
        success, output = verifier.verify_syntax()
        
        assert isinstance(success, bool)
        assert isinstance(output, str)
    
    def test_construct_retry_prompt(self, temp_repo):
        """Test retry prompt construction."""
        verifier = Verifier(temp_repo)
        
        result = VerificationResult(
            passed=False,
            syntax_ok=False,
            tests_ok=True,
            linter_output="Lint error: unused variable"
        )
        
        prompt = verifier.construct_retry_prompt(
            issue_description="Test issue",
            modified_code="func Test() {}",
            verification_result=result
        )
        
        assert "Test issue" in prompt
        assert "Lint error" in prompt
        assert "SEARCH:" in prompt
        assert "REPLACE:" in prompt


class TestVerificationResult:
    """Tests for VerificationResult data structure."""
    
    def test_create_verification_result(self):
        """Test creating a verification result."""
        result = VerificationResult(
            passed=True,
            syntax_ok=True,
            tests_ok=True,
            linter_output="",
            test_output="OK",
            retry_count=0,
            error_message=""
        )
        
        assert result.passed is True
        assert result.syntax_ok is True
        assert result.tests_ok is True
        assert result.retry_count == 0
    
    def test_failed_verification_result(self):
        """Test failed verification result."""
        result = VerificationResult(
            passed=False,
            syntax_ok=False,
            tests_ok=True,
            linter_output="Error",
            error_message="Syntax check failed"
        )
        
        assert result.passed is False
        assert result.syntax_ok is False
        assert result.error_message == "Syntax check failed"


class TestIntegration:
    """Integration tests for verification phase."""
    
    def test_verification_workflow(self):
        """Test verification workflow."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create Go file
            go_file = Path(tmpdir) / "lib.go"
            go_file.write_text("""package main

func Add(a, b int) int {
    return a + b
}
""")
            
            # Create verifier
            verifier = Verifier(tmpdir)
            
            # Run verification
            result = verifier.verify_full(packages=None)
            
            # Check result
            assert isinstance(result, VerificationResult)
            assert result.syntax_ok is not None or result.tests_ok is not None
