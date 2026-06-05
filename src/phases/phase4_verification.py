"""Phase 4: Verification Loop - Validate patches and retry on failure."""

from typing import Tuple, List
from src.logger import setup_logger
from src.models.data_structures import VerificationResult, PatchBlock
from src.verification.verifier import Verifier
from src.llm.ollama_client import OllamaClient, OllamaError
from src.diff.diff_parser import DiffParser, DiffParseError
from src.diff.patch_applier import PatchApplier, PatchApplyError
from src.utils import file_utils, git_utils

logger = setup_logger(__name__)


class VerificationPhaseError(Exception):
    """Raised when Phase 4 verification fails."""
    pass


def run_verification_phase(
    repo_path: str,
    modified_packages: List[str],
    issue_description: str = None,
    max_retries: int = 3
) -> VerificationResult:
    """
    Run Phase 4: Verify patches and retry on failure.
    
    Args:
        repo_path: Path to repository
        modified_packages: List of packages to test (e.g., ["./", "./middleware"])
        issue_description: Original issue description (for retry prompts)
        max_retries: Maximum retry attempts
    
    Returns:
        VerificationResult object
    
    Raises:
        VerificationPhaseError: If verification fails after retries
    """
    logger.info("=" * 60)
    logger.info("PHASE 4: VERIFICATION LOOP")
    logger.info("=" * 60)
    
    try:
        verifier = Verifier(repo_path)
        llm = OllamaClient()
        
        # 1. Initial verification (without LLM)
        logger.info("Running initial verification...")
        result = verifier.verify_full(packages=modified_packages)
        
        if result.passed:
            logger.info("✓ VERIFICATION PASSED")
            return result
        
        logger.warning("✗ Verification failed, entering retry loop...")
        
        # 2. Retry loop with LLM feedback
        retry_count = 0
        
        while retry_count < max_retries:
            retry_count += 1
            logger.info(f"\nRetry {retry_count}/{max_retries}")
            
            # Construct retry prompt
            logger.info("Requesting fix from LLM...")
            
            # Get current code
            modified_code = ""
            for file_path in git_utils.get_modified_files(repo_path):
                full_path = f"{repo_path}/{file_path}"
                modified_code += f"--- {file_path} ---\n"
                modified_code += file_utils.read_file(full_path) + "\n\n"
            
            # Construct and send retry prompt
            retry_prompt = verifier.construct_retry_prompt(
                issue_description or "Unknown issue",
                modified_code,
                result
            )
            
            try:
                llm_output = llm.generate(retry_prompt, timeout=120)
                logger.debug(f"LLM output: {llm_output[:200]}...")
            except OllamaError as e:
                logger.error(f"LLM generation failed: {e}")
                raise VerificationPhaseError(f"LLM error during retry: {e}")
            
            # Parse new patches
            try:
                patches = DiffParser.parse_blocks(llm_output)
                DiffParser.validate_blocks(patches)
            except DiffParseError as e:
                logger.warning(f"Failed to parse retry patches: {e}")
                continue
            
            # Apply patches
            try:
                applier = PatchApplier(repo_path)
                successful, failed = applier.apply_patches(patches)
                
                if successful == 0:
                    logger.warning("No patches applied from retry")
                    continue
                
                logger.info(f"Applied {successful} retry patches")
            except PatchApplyError as e:
                logger.warning(f"Failed to apply retry patches: {e}")
                continue
            
            # Re-verify
            logger.info("Re-verifying...")
            result = verifier.verify_full(packages=modified_packages)
            result.retry_count = retry_count
            
            if result.passed:
                logger.info(f"✓ VERIFICATION PASSED (after {retry_count} retries)")
                return result
            
            logger.warning(f"Still failing after retry {retry_count}")
        
        # Max retries reached
        logger.warning(f"✗ Max retries ({max_retries}) reached")
        result.retry_count = max_retries
        result.error_message = f"Verification failed after {max_retries} retries"
        
        # Return partial result to continue to next phase
        logger.info("Proceeding with partial fix to finalization phase...")
        return result
    
    except VerificationPhaseError as e:
        logger.error(f"✗ VERIFICATION PHASE ERROR: {e}")
        raise
    except Exception as e:
        logger.error(f"✗ UNEXPECTED ERROR IN VERIFICATION: {e}", exc_info=True)
        raise VerificationPhaseError(f"Unexpected error: {e}")
