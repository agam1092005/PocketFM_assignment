"""Phase 2: Issue Retrieval - Map GitHub issue to relevant code chunks."""

from src.logger import setup_logger
from src.models.data_structures import GitIssue, RepositoryIndex, RetrievalResult
from src.retrieval.lexical_search import LexicalSearcher
from src.retrieval.context_assembler import ContextAssembler

logger = setup_logger(__name__)


class RetrievalPhaseError(Exception):
    """Raised when Phase 2 retrieval fails."""
    pass


def run_retrieval_phase(
    issue: GitIssue,
    index: RepositoryIndex,
    top_k: int = 10,
    token_budget: int = 6000,
    include_tests: bool = True
) -> RetrievalResult:
    """
    Run Phase 2: Retrieve relevant code chunks for a GitHub issue.
    
    Args:
        issue: GitHub issue
        index: Repository index from Phase 1
        top_k: Number of top results to consider
        token_budget: Maximum tokens for context
        include_tests: Whether to include test files
    
    Returns:
        RetrievalResult with assembled context
    
    Raises:
        RetrievalPhaseError: If retrieval fails
    """
    logger.info("=" * 60)
    logger.info("PHASE 2: ISSUE RETRIEVAL")
    logger.info("=" * 60)
    
    try:
        # 1. Initialize lexical searcher
        logger.info("Initializing lexical searcher...")
        searcher = LexicalSearcher(index)
        
        # 2. Search for relevant chunks
        logger.info(f"Searching for relevant chunks (top-{top_k})...")
        logger.debug(f"Issue: {issue.title}")
        logger.debug(f"Description: {issue.description[:100]}...")
        
        # Combine issue title and description for search
        query_text = f"{issue.title}\n\n{issue.description}"
        
        # Search with boosting for exact file references
        chunks_with_scores = searcher.search_with_boost(
            query_text,
            top_k=top_k,
            boost_exact_refs=True
        )
        
        if not chunks_with_scores:
            logger.warning("No relevant chunks found")
            raise RetrievalPhaseError("No relevant code chunks found for issue")
        
        logger.info(f"✓ Found {len(chunks_with_scores)} relevant chunks")
        
        # Print top results
        for i, (chunk, score) in enumerate(chunks_with_scores[:5], 1):
            logger.info(f"  {i}. {chunk.file_path} (score: {score:.2f})")
        
        # 3. Assemble context
        logger.info("Assembling context for LLM...")
        assembler = ContextAssembler(token_budget=token_budget)
        
        result = assembler.assemble(
            issue=issue,
            retrieved_chunks=chunks_with_scores,
            index=index,
            include_tests=include_tests
        )
        
        logger.info(f"✓ Context assembled ({result.token_count} tokens)")
        logger.info(f"  Source files: {len(result.relevant_chunks)}")
        logger.info(f"  Packages to test: {result.modified_packages}")
        
        logger.info("=" * 60)
        logger.info("✓ RETRIEVAL PHASE COMPLETE")
        logger.info("=" * 60)
        
        return result
    
    except RetrievalPhaseError as e:
        logger.error(f"✗ RETRIEVAL FAILED: {e}")
        raise
    except Exception as e:
        logger.error(f"✗ UNEXPECTED ERROR IN RETRIEVAL: {e}", exc_info=True)
        raise RetrievalPhaseError(f"Unexpected error: {e}")
