"""Run Go tests on modified packages."""

from typing import List, Tuple, Dict
from src.logger import setup_logger
from src.utils import process_utils

logger = setup_logger(__name__)


class TestRunnerError(Exception):
    """Raised when test execution fails."""
    pass


class TestRunner:
    """Execute Go tests on modified packages."""
    
    def __init__(self, repo_path: str):
        """
        Initialize test runner.
        
        Args:
            repo_path: Path to repository
        """
        self.repo_path = repo_path
    
    def run_tests(
        self,
        packages: List[str] = None,
        timeout: int = 300
    ) -> Tuple[bool, str]:
        """
        Run tests on specified packages.
        
        Args:
            packages: List of packages to test (e.g., ["./", "./middleware"])
                     If None, runs all tests
            timeout: Timeout in seconds
        
        Returns:
            Tuple of (success, output)
        """
        logger.info("Running tests...")
        
        if packages:
            logger.info(f"Testing packages: {packages}")
        else:
            logger.info("Testing all packages")
        
        try:
            success, output = process_utils.run_go_test(
                self.repo_path,
                packages=packages
            )
            
            if success:
                logger.info("✓ All tests passed")
            else:
                logger.warning(f"Test failures:\n{output[:500]}")
            
            return success, output
        
        except process_utils.ProcessError as e:
            logger.error(f"Test execution failed: {e}")
            return False, str(e)
    
    def extract_failing_tests(self, output: str) -> List[str]:
        """
        Extract failing test names from test output.
        
        Args:
            output: Test output
        
        Returns:
            List of failing test names
        """
        failing = []
        
        for line in output.split('\n'):
            # Look for lines like "--- FAIL: TestName"
            if '--- FAIL:' in line:
                parts = line.split('---')
                if len(parts) >= 2:
                    test_name = parts[1].replace('FAIL:', '').strip()
                    failing.append(test_name)
        
        return failing
    
    def extract_error_summary(self, output: str) -> str:
        """
        Extract error summary from test output.
        
        Args:
            output: Test output
        
        Returns:
            Error summary
        """
        lines = []
        capture = False
        
        for line in output.split('\n'):
            # Start capturing from first FAIL
            if '--- FAIL:' in line:
                capture = True
            
            if capture:
                lines.append(line)
                
                # Stop after 50 lines to keep it manageable
                if len(lines) > 50:
                    break
        
        return '\n'.join(lines) if lines else "No test output found"
