"""Phase 1: Repository Indexing - Build in-memory index of Go code."""

from src.logger import setup_logger
from src.models.data_structures import RepositoryIndex
from src.indexer.repository_indexer import build_index, print_index_stats, IndexingError

logger = setup_logger(__name__)


class IndexingPhaseError(Exception):
    """Raised when Phase 1 indexing fails."""
    pass


def run_indexing_phase(repo_path: str) -> RepositoryIndex:
    """
    Run Phase 1: Build in-memory index of repository.
    
    Args:
        repo_path: Path to prepared repository
    
    Returns:
        RepositoryIndex object
    
    Raises:
        IndexingPhaseError: If indexing fails
    """
    logger.info("=" * 60)
    logger.info("PHASE 1: REPOSITORY INDEXING")
    logger.info("=" * 60)
    
    try:
        # Build the index
        index = build_index(repo_path)
        
        # Print statistics
        print_index_stats(index)
        
        logger.info("=" * 60)
        logger.info("✓ INDEXING PHASE COMPLETE")
        logger.info("=" * 60)
        
        return index
    
    except IndexingError as e:
        logger.error(f"✗ INDEXING FAILED: {e}")
        raise IndexingPhaseError(f"Indexing failed: {e}")
    except Exception as e:
        logger.error(f"✗ UNEXPECTED ERROR IN INDEXING: {e}")
        raise IndexingPhaseError(f"Unexpected error: {e}")
