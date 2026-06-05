"""Verification loop orchestrator."""

from typing import Tuple, Optional
from src.logger import setup_logger
from src.models.data_structures import VerificationResult, PatchBlock
from src.verification.syntax_checker import SyntaxChecker
from src.verification.test_runner import TestRunner

logger = setup_logger(__name__)


class VerifierError(Exception):
    """Raised when verification fails."""
    pass


class Verifier:
    """Orchestrate syntax and test verification."""
    
    def __init__(self, repo_path: str):
        """
        Initialize verifier.
        
        Args:
            repo_path: Path to repository
        """
        self.repo_path = repo_path
        self.syntax_checker = SyntaxChecker(repo_path)
        self.test_runner = TestRunner(repo_path)
    
    def verify_syntax(self) -> Tuple[bool, str]:
        """
        Verify syntax (gofmt + lint).
        
        Returns:
            Tuple of (success, output)
        """
        logger.info("=" * 60)
        logger.info("SYNTAX CHECK")
        logger.info("=" * 60)
        
        success, output = self.syntax_checker.check_syntax()
        
        if success:
            logger.info("✓ Syntax verification passed")
        else:
            logger.warning("✗ Syntax verification failed")
        
        return success, output
    
    def verify_tests(
        self,
        packages: list = None
    ) -> Tuple[bool, str]:
        """
        Verify tests pass.
        
        Args:
            packages: Optional list of packages to test
        
        Returns:
            Tuple of (success, output)
        """
        logger.info("=" * 60)
        logger.info("TEST VERIFICATION")
        logger.info("=" * 60)
        
        success, output = self.test_runner.run_tests(packages=packages)
        
        if success:
            logger.info("✓ Test verification passed")
        else:
            logger.warning("✗ Test verification failed")
        
        return success, output
    
    def verify_full(
        self,
        packages: list = None
    ) -> VerificationResult:
        """
        Run full verification (syntax + tests).
        
        Args:
            packages: Optional list of packages to test
        
        Returns:
            VerificationResult object
        """
        logger.info("=" * 60)
        logger.info("FULL VERIFICATION")
        logger.info("=" * 60)
        
        result = VerificationResult(
            passed=False,
            syntax_ok=False,
            tests_ok=False,
        )
        
        # 1. Syntax check
        syntax_ok, syntax_output = self.verify_syntax()
        result.syntax_ok = syntax_ok
        result.linter_output = syntax_output
        
        if not syntax_ok:
            logger.warning("Syntax check failed, skipping tests")
            result.error_message = "Syntax check failed"
            return result
        
        # 2. Test verification
        tests_ok, test_output = self.verify_tests(packages=packages)
        result.tests_ok = tests_ok
        result.test_output = test_output
        
        # 3. Determine overall result
        result.passed = syntax_ok and tests_ok
        
        if result.passed:
            logger.info("✓ ALL VERIFICATIONS PASSED")
        else:
            if not tests_ok:
                result.error_message = "Test verification failed"
                failing = self.test_runner.extract_failing_tests(test_output)
                if failing:
                    result.error_message = f"Failing tests: {', '.join(failing)}"
        
        return result
    
    def construct_retry_prompt(
        self,
        issue_description: str,
        modified_code: str,
        verification_result: VerificationResult,
        test_code: Optional[str] = None
    ) -> str:
        """
        Construct a retry prompt for the LLM based on verification failures.
        
        Args:
            issue_description: Original issue description
            modified_code: Current modified code
            verification_result: Result of verification
            test_code: Optional test code that failed
        
        Returns:
            Formatted retry prompt
        """
        prompt = f"""Your previous patch has verification failures:

ISSUE:
{issue_description}

VERIFICATION FAILURES:
"""
        
        if not verification_result.syntax_ok:
            prompt += f"\nSYNTAX/LINT ERRORS:\n{verification_result.linter_output[:1000]}\n"
        
        if not verification_result.tests_ok:
            prompt += f"\nTEST FAILURES:\n{verification_result.test_output[:1000]}\n"
        
        prompt += f"""
CURRENT MODIFIED CODE:
{modified_code}

"""
        
        if test_code:
            prompt += f"""RELEVANT TEST CODE:
{test_code}

"""
        
        prompt += """Generate a corrected SEARCH/REPLACE block to fix these issues:

---
SEARCH:
[exact code block that needs fixing]

REPLACE:
[corrected code block]
---
"""
        
        return prompt
