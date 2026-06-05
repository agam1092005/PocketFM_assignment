"""Phase 3: Code Modification - Generate and apply SEARCH/REPLACE patches."""

from src.logger import setup_logger
from src.models.data_structures import RetrievalResult
from src.llm.ollama_client import OllamaClient, OllamaError
from src.diff.diff_parser import DiffParser, DiffParseError
from src.diff.patch_applier import PatchApplier, PatchApplyError

logger = setup_logger(__name__)


class ModificationPhaseError(Exception):
    """Raised when Phase 3 modification fails."""
    pass


def _construct_prompt(retrieval_result: RetrievalResult) -> str:
    """
    Construct the prompt for the LLM.
    
    Args:
        retrieval_result: Result from Phase 2
    
    Returns:
        Formatted prompt with instructions
    """
    # Get the prompt instruction
    instruction = DiffParser.format_prompt_instruction()
    
    # Construct full prompt
    prompt = f"""{instruction}

Now, fix the following GitHub issue:

{retrieval_result.context_text}

Generate your SEARCH/REPLACE blocks now:
"""
    
    return prompt


def run_modification_phase(
    retrieval_result: RetrievalResult,
    repo_path: str,
    max_retries: int = 3
) -> Tuple[bool, list, str]:
    """
    Run Phase 3: Generate and apply code modifications.
    
    Args:
        retrieval_result: Result from Phase 2 (issue + context)
        repo_path: Path to repository
        max_retries: Maximum retries for patch generation
    
    Returns:
        Tuple of (success, applied_patches, final_output)
    
    Raises:
        ModificationPhaseError: If modification fails
    """
    from typing import Tuple
    
    logger.info("=" * 60)
    logger.info("PHASE 3: CODE MODIFICATION")
    logger.info("=" * 60)
    
    try:
        # 1. Initialize LLM client
        logger.info("Initializing Ollama client...")
        try:
            llm = OllamaClient()
            llm._verify_connection()
            logger.info(f"✓ Connected to Ollama ({llm.model})")
        except OllamaError as e:
            raise ModificationPhaseError(f"Ollama connection failed: {e}")
        
        # 2. Generate patches using LLM
        logger.info("Generating patches with LLM...")
        prompt = _construct_prompt(retrieval_result)
        
        try:
            llm_output = llm.generate(prompt, timeout=120)
            logger.debug(f"LLM output length: {len(llm_output)} chars")
        except OllamaError as e:
            raise ModificationPhaseError(f"LLM generation failed: {e}")
        
        # 3. Parse SEARCH/REPLACE blocks
        logger.info("Parsing SEARCH/REPLACE blocks...")
        try:
            patches = DiffParser.parse_blocks(llm_output)
            logger.info(f"✓ Parsed {len(patches)} patches")
        except DiffParseError as e:
            raise ModificationPhaseError(f"Diff parsing failed: {e}")
        
        # 4. Validate patches
        logger.info("Validating patches...")
        try:
            valid, invalid = DiffParser.validate_blocks(patches)
            if invalid > 0:
                logger.warning(f"  {invalid} invalid patches (ignoring)")
            patches = [p for p in patches if p.is_valid]
        except DiffParseError as e:
            raise ModificationPhaseError(f"Patch validation failed: {e}")
        
        if not patches:
            raise ModificationPhaseError("No valid patches to apply")
        
        # 5. Apply patches
        logger.info("Applying patches to repository...")
        applier = PatchApplier(repo_path)
        
        try:
            successful, failed = applier.apply_patches(
                patches,
                target_files=[c.file_path for c in retrieval_result.relevant_chunks]
            )
        except PatchApplyError as e:
            raise ModificationPhaseError(f"Patch application failed: {e}")
        
        if successful == 0:
            raise ModificationPhaseError("Failed to apply any patches")
        
        # 6. Generate summary
        logger.info("✓ Patches applied successfully")
        
        modified_files = applier.get_modified_files()
        summary = applier.get_patch_summary()
        
        logger.info("=" * 60)
        logger.info("✓ MODIFICATION PHASE COMPLETE")
        logger.info("=" * 60)
        logger.info(f"Modified files: {len(modified_files)}")
        logger.info(summary)
        
        return True, patches, llm_output
    
    except ModificationPhaseError as e:
        logger.error(f"✗ MODIFICATION FAILED: {e}")
        raise
    except Exception as e:
        logger.error(f"✗ UNEXPECTED ERROR IN MODIFICATION: {e}", exc_info=True)
        raise ModificationPhaseError(f"Unexpected error: {e}")
