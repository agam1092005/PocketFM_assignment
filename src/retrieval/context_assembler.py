"""Assemble context for LLM from issue and retrieved chunks."""

from typing import List, Optional, Tuple
from src.logger import setup_logger
from src.models.data_structures import (
    GitIssue,
    FileChunk,
    RepositoryIndex,
    RetrievalResult,
)

logger = setup_logger(__name__)


class ContextAssembler:
    """Assemble context from issue + code chunks for LLM."""
    
    # Rough token counting: 1 token ≈ 4 characters (OpenAI estimate)
    CHARS_PER_TOKEN = 4
    
    def __init__(self, token_budget: int = 6000):
        """
        Initialize context assembler.
        
        Args:
            token_budget: Maximum tokens to include in context
        """
        self.token_budget = token_budget
        self.issue_budget = int(token_budget * 0.15)  # 15% for issue
        self.code_budget = int(token_budget * 0.85)   # 85% for code
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text.
        
        Args:
            text: Text to estimate
        
        Returns:
            Estimated token count
        """
        return len(text) // self.CHARS_PER_TOKEN
    
    def truncate_issue(self, issue: GitIssue) -> str:
        """
        Truncate issue to fit budget.
        
        Args:
            issue: GitHub issue
        
        Returns:
            Truncated issue text
        """
        issue_text = f"ISSUE #{issue.issue_id}: {issue.title}\n\n{issue.description}"
        
        tokens = self.estimate_tokens(issue_text)
        if tokens <= self.issue_budget:
            return issue_text
        
        # Truncate description
        chars_allowed = self.issue_budget * self.CHARS_PER_TOKEN
        header = f"ISSUE #{issue.issue_id}: {issue.title}\n\n"
        desc_allowed = chars_allowed - len(header)
        
        description = issue.description[:desc_allowed]
        if not description.endswith('.'):
            description = description.rsplit(' ', 1)[0] + '...'
        
        return header + description
    
    def select_chunks_with_budget(
        self,
        chunks_with_scores: List[Tuple[FileChunk, float]],
        budget: int,
        prefer_source_files: bool = True
    ) -> List[FileChunk]:
        """
        Select chunks that fit within token budget.
        
        Prioritizes source files over test files if prefer_source_files is True.
        
        Args:
            chunks_with_scores: List of (FileChunk, score) tuples
            budget: Token budget
            prefer_source_files: If True, prioritize source files over test files
        
        Returns:
            List of FileChunks that fit in budget
        """
        selected = []
        used_tokens = 0
        
        logger.debug(f"Starting budget-based selection. Budget: {budget} tokens")
        logger.debug(f"Received {len(chunks_with_scores)} chunks to consider")
        
        # If prefer_source_files, separate and prioritize source files
        if prefer_source_files:
            source_chunks = [
                (c, s) for c, s in chunks_with_scores 
                if c.file_type.value == 'source'
            ]
            test_chunks = [
                (c, s) for c, s in chunks_with_scores 
                if c.file_type.value != 'source'
            ]
            # Process source files first, then test files
            prioritized_chunks = source_chunks + test_chunks
        else:
            prioritized_chunks = chunks_with_scores
        
        for i, (chunk, score) in enumerate(prioritized_chunks):
            chunk_tokens = self.estimate_tokens(chunk.content)
            
            logger.debug(
                f"  Chunk {i+1}: {chunk.file_path} ({chunk.file_type.value}, "
                f"{chunk_tokens} tokens)"
            )
            
            if used_tokens + chunk_tokens <= budget:
                selected.append(chunk)
                used_tokens += chunk_tokens
                logger.debug(
                    f"    ✓ Selected ({chunk_tokens} tokens, total: {used_tokens})"
                )
            else:
                logger.debug(
                    f"    ✗ Skipped - exceeds budget (would be {used_tokens + chunk_tokens})"
                )
                # Stop here to preserve ranking
                break
        
        return selected
    
    def get_test_files(
        self,
        source_files: List[FileChunk],
        index: RepositoryIndex
    ) -> List[FileChunk]:
        """
        Get test files associated with source files.
        
        Args:
            source_files: List of source FileChunks
            index: RepositoryIndex
        
        Returns:
            List of test FileChunks
        """
        test_files = []
        
        for chunk in source_files:
            # Convert source file to test file name
            if chunk.file_path.endswith('_test.go'):
                continue  # Already a test file
            
            test_path = chunk.file_path.replace('.go', '_test.go')
            
            if test_path in index.chunks:
                test_chunk = index.chunks[test_path]
                test_files.append(test_chunk)
                logger.debug(f"Found test file: {test_path}")
        
        return test_files
    
    def extract_test_dirs(self, chunks: List[FileChunk]) -> List[str]:
        """
        Extract directory paths for testing from chunks.
        
        Args:
            chunks: List of FileChunks
        
        Returns:
            List of unique relative directories
        """
        from pathlib import Path
        
        dirs = set()
        
        for chunk in chunks:
            if chunk.file_path:
                file_dir = str(Path(chunk.file_path).parent)
                if file_dir == '.':
                    dirs.add('./')
                else:
                    dirs.add(f"./{file_dir}")
        
        return sorted(dirs)
    
    def format_context(
        self,
        issue: GitIssue,
        source_chunks: List[FileChunk],
        test_chunks: List[FileChunk]
    ) -> str:
        """
        Format context for LLM.
        
        Args:
            issue: GitHub issue
            source_chunks: Source code chunks
            test_chunks: Test code chunks
        
        Returns:
            Formatted context string
        """
        lines = []
        
        # Issue section
        lines.append("=" * 80)
        lines.append("GITHUB ISSUE")
        lines.append("=" * 80)
        lines.append(f"ID: {issue.issue_id}")
        lines.append(f"Title: {issue.title}")
        lines.append("")
        lines.append("Description:")
        lines.append(issue.description)
        lines.append("")
        
        # Source code section
        if source_chunks:
            lines.append("=" * 80)
            lines.append("RELEVANT SOURCE CODE")
            lines.append("=" * 80)
            
            for chunk in source_chunks:
                lines.append(f"\n--- File: {chunk.file_path} (package: {chunk.package}) ---")
                lines.append(f"--- Lines: {chunk.line_count} ---")
                lines.append(chunk.content)
                lines.append("")
        
        # Test code section
        if test_chunks:
            lines.append("=" * 80)
            lines.append("ASSOCIATED TEST CODE")
            lines.append("=" * 80)
            
            for chunk in test_chunks:
                lines.append(f"\n--- File: {chunk.file_path} (package: {chunk.package}) ---")
                lines.append(f"--- Lines: {chunk.line_count} ---")
                lines.append(chunk.content)
                lines.append("")
        
        lines.append("=" * 80)
        
        return '\n'.join(lines)
    
    def assemble(
        self,
        issue: GitIssue,
        retrieved_chunks: List[Tuple[FileChunk, float]],
        index: RepositoryIndex,
        include_tests: bool = True
    ) -> RetrievalResult:
        """
        Assemble complete context for LLM.
        
        Args:
            issue: GitHub issue
            retrieved_chunks: Retrieved code chunks with scores
            index: Repository index (for finding tests)
            include_tests: Whether to include test files
        
        Returns:
            RetrievalResult object
        """
        logger.info("Assembling context for LLM...")
        
        # Truncate issue to budget
        issue_text = self.truncate_issue(issue)
        issue_tokens = self.estimate_tokens(issue_text)
        
        logger.debug(f"Issue: {issue_tokens} tokens")
        
        # Select source chunks within budget
        source_chunks = self.select_chunks_with_budget(
            retrieved_chunks,
            self.code_budget
        )
        
        logger.info(f"Selected {len(source_chunks)} source chunks")
        
        # Get test files
        test_chunks = []
        if include_tests:
            test_chunks = self.get_test_files(source_chunks, index)
            logger.info(f"Found {len(test_chunks)} test files")
        
        # Get packages for Phase 4 (test execution)
        test_dirs = self.extract_test_dirs(source_chunks)
        
        # Format context
        context_text = self.format_context(issue, source_chunks, test_chunks)
        
        # Count total tokens
        total_tokens = (
            issue_tokens +
            self.estimate_tokens(context_text) -
            self.estimate_tokens(issue_text)
        )
        
        logger.info(f"Final context: {total_tokens} tokens")
        
        return RetrievalResult(
            issue=issue,
            relevant_chunks=source_chunks,
            modified_packages=test_dirs,
            context_text=context_text,
            token_count=total_tokens
        )
