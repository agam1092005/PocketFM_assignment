"""Data structures for the system."""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import Enum


class FileType(Enum):
    """File type classification."""
    SOURCE = "source"      # Regular .go file
    TEST = "test"          # *_test.go file
    VENDOR = "vendor"      # Vendored code (skip)
    GENERATED = "generated"  # Generated code (skip)


@dataclass
class FileChunk:
    """Represents a chunk of a Go file (MVP: file-level)."""
    file_path: str          # Relative path (e.g., "gin.go")
    package: str            # Package name (e.g., "main" or "gin")
    content: str            # Full file content (MVP: entire file)
    file_type: FileType     # Source, test, vendor, or generated
    keywords: List[str] = field(default_factory=list)  # Extracted keywords
    line_count: int = 0     # Total lines in file
    size_bytes: int = 0     # File size in bytes
    
    def __post_init__(self):
        """Calculate metadata after initialization."""
        if not self.line_count:
            self.line_count = len(self.content.split('\n'))
        if not self.size_bytes:
            self.size_bytes = len(self.content.encode('utf-8'))


@dataclass
class RepositoryIndex:
    """In-memory index of a repository."""
    chunks: Dict[str, FileChunk] = field(default_factory=dict)  # path -> FileChunk
    keyword_index: Dict[str, List[str]] = field(default_factory=dict)  # keyword -> [file_paths]
    repo_url: str = ""
    repo_path: str = ""
    indexed_at: str = ""  # ISO format timestamp
    total_files: int = 0
    total_lines: int = 0
    
    def add_chunk(self, chunk: FileChunk) -> None:
        """Add a chunk to the index."""
        self.chunks[chunk.file_path] = chunk
        
        # Index keywords
        for keyword in chunk.keywords:
            if keyword not in self.keyword_index:
                self.keyword_index[keyword] = []
            if chunk.file_path not in self.keyword_index[keyword]:
                self.keyword_index[keyword].append(chunk.file_path)
    
    def get_chunk(self, file_path: str) -> Optional[FileChunk]:
        """Get a chunk by file path."""
        return self.chunks.get(file_path)
    
    def find_by_keyword(self, keyword: str, limit: int = 10) -> List[FileChunk]:
        """Find chunks containing a keyword."""
        file_paths = self.keyword_index.get(keyword, [])[:limit]
        return [self.chunks[path] for path in file_paths if path in self.chunks]
    
    def stats(self) -> Dict[str, int]:
        """Get index statistics."""
        return {
            "total_files": len(self.chunks),
            "total_lines": sum(c.line_count for c in self.chunks.values()),
            "total_size_bytes": sum(c.size_bytes for c in self.chunks.values()),
            "total_keywords": len(self.keyword_index),
        }


@dataclass
class GitIssue:
    """Represents a GitHub issue."""
    issue_id: str           # e.g., "1234"
    title: str              # Issue title
    description: str        # Full description
    url: str                # GitHub URL
    labels: List[str] = field(default_factory=list)
    created_at: str = ""    # ISO format
    updated_at: str = ""    # ISO format


@dataclass
class RetrievalResult:
    """Result of issue retrieval (Phase 2)."""
    issue: GitIssue
    relevant_chunks: List[FileChunk]  # Top-k relevant chunks
    modified_packages: List[str]       # Packages likely to be modified
    context_text: str                  # Assembled context for LLM
    token_count: int = 0               # Estimated tokens in context


@dataclass
class PatchBlock:
    """Represents a SEARCH/REPLACE block from LLM output."""
    search_text: str        # Text to find
    replace_text: str       # Text to replace with
    file_path: str = ""     # File to apply to (if determinable)
    is_valid: bool = True   # Whether patch was successfully parsed


@dataclass
class VerificationResult:
    """Result of verification (Phase 4)."""
    passed: bool                        # Overall pass/fail
    syntax_ok: bool                     # Syntax check passed
    tests_ok: bool                      # Tests passed
    linter_output: str = ""             # Linter output if failed
    test_output: str = ""               # Test output if failed
    retry_count: int = 0                # Number of retries
    error_message: str = ""             # Error message if failed


@dataclass
class PRSummary:
    """Generated PR summary."""
    title: str                          # PR title (<72 chars)
    body: str                           # PR description
    files_changed: List[str] = field(default_factory=list)
    lines_added: int = 0
    lines_removed: int = 0


@dataclass
class FinalArtifact:
    """Final output artifact."""
    issue_id: str
    status: str                         # "success", "partial", "failed"
    files_modified: List[str]
    diff: str                           # git diff output
    pr_summary: Optional[PRSummary] = None
    verification: Optional[VerificationResult] = None
    error_message: str = ""
    log_file: str = ""                  # Path to log file
