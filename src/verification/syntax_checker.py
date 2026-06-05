"""Syntax checking with gofmt and golangci-lint."""

from typing import Tuple
from src.logger import setup_logger
from src.utils import process_utils

logger = setup_logger(__name__)


class SyntaxCheckError(Exception):
    """Raised when syntax checking fails."""
    pass


class SyntaxChecker:
    """Check Go code syntax with gofmt and linters."""
    
    def __init__(self, repo_path: str):
        """
        Initialize syntax checker.
        
        Args:
            repo_path: Path to repository
        """
        self.repo_path = repo_path
    
    def run_gofmt(self) -> Tuple[bool, str]:
        """
        Run gofmt on repository.
        
        Args:
            repo_path: Path to repository
        
        Returns:
            Tuple of (success, output)
        """
        logger.info("Running gofmt...")
        
        try:
            success, output = process_utils.run_go_fmt(self.repo_path)
            
            if success:
                logger.info("✓ gofmt passed")
            else:
                logger.warning(f"gofmt issues found:\n{output[:500]}")
            
            return success, output
        
        except process_utils.ProcessError as e:
            logger.error(f"gofmt failed: {e}")
            return False, str(e)
    
    def run_golangci_lint(self) -> Tuple[bool, str]:
        """
        Run golangci-lint on repository.
        
        Returns:
            Tuple of (success, output)
        """
        logger.info("Running golangci-lint...")
        
        try:
            success, output = process_utils.run_golangci_lint(self.repo_path)
            
            if success:
                logger.info("✓ golangci-lint passed")
            else:
                logger.warning(f"Lint issues found:\n{output[:500]}")
            
            return success, output
        
        except process_utils.ProcessError as e:
            logger.error(f"golangci-lint failed: {e}")
            return False, str(e)
    
    def check_syntax(self) -> Tuple[bool, str]:
        """
        Run full syntax check (gofmt + lint).
        
        Returns:
            Tuple of (all_passed, combined_output)
        """
        logger.info("Running syntax checks...")
        
        outputs = []
        all_passed = True
        
        # Run gofmt
        fmt_ok, fmt_output = self.run_gofmt()
        outputs.append(f"GOFMT:\n{fmt_output}")
        if not fmt_ok:
            all_passed = False
        
        # Run linter
        lint_ok, lint_output = self.run_golangci_lint()
        outputs.append(f"GOLANGCI-LINT:\n{lint_output}")
        if not lint_ok:
            all_passed = False
        
        combined = '\n\n'.join(outputs)
        
        if all_passed:
            logger.info("✓ All syntax checks passed")
        else:
            logger.warning("✗ Syntax check failures")
        
        return all_passed, combined
