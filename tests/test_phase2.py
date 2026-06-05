"""Tests for Phase 2: Issue Retrieval."""

import pytest
from src.retrieval.lexical_search import LexicalSearcher
from src.retrieval.context_assembler import ContextAssembler
from src.models.data_structures import (
    FileChunk,
    RepositoryIndex,
    GitIssue,
    FileType,
)


class TestLexicalSearcher:
    """Tests for lexical (BM25) search."""
    
    @pytest.fixture
    def sample_index(self, sample_go_file):
        """Create a sample repository index."""
        index = RepositoryIndex()
        
        chunk1 = FileChunk(
            file_path="context.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=["engine", "context", "run"],
        )
        
        chunk2 = FileChunk(
            file_path="middleware.go",
            package="main",
            content="// Middleware handling\nfunc NewMiddleware() {}",
            file_type=FileType.SOURCE,
            keywords=["middleware", "handler"],
        )
        
        index.add_chunk(chunk1)
        index.add_chunk(chunk2)
        
        return index
    
    def test_lexical_searcher_creation(self, sample_index):
        """Test LexicalSearcher initialization."""
        searcher = LexicalSearcher(sample_index)
        
        assert searcher.index is sample_index
        assert searcher.total_docs == 2
        assert len(searcher.doc_lengths) == 2
    
    def test_tokenization(self, sample_index):
        """Test text tokenization."""
        searcher = LexicalSearcher(sample_index)
        
        tokens = searcher._tokenize("Hello World from Go")
        assert "hello" in tokens
        assert "world" in tokens
        assert "from" in tokens
        assert "go" in tokens
    
    def test_keyword_extraction_from_issue(self, sample_index):
        """Test keyword extraction from issue text."""
        searcher = LexicalSearcher(sample_index)
        
        issue_text = "Request context lost after middleware panic in the handler"
        keywords = searcher._extract_keywords_from_issue(issue_text)
        
        assert len(keywords) > 0
        # Title (first line) gets weight 2.0
        assert keywords.get("request", 0) >= 1.0
        assert keywords.get("context", 0) >= 1.0
    
    def test_file_reference_extraction(self, sample_index):
        """Test extracting explicit file references from issue."""
        searcher = LexicalSearcher(sample_index)
        
        issue_text = "Bug in context.go affecting middleware.go"
        files = searcher._extract_file_references(issue_text)
        
        assert "context.go" in files or "middleware.go" in files
    
    def test_search_basic(self, sample_index):
        """Test basic lexical search."""
        searcher = LexicalSearcher(sample_index)
        
        query = "Context and Engine issues"
        results = searcher.search(query, top_k=2)
        
        assert len(results) > 0
        # Should return (chunk, score) tuples
        chunk, score = results[0]
        assert isinstance(chunk, FileChunk)
        assert isinstance(score, float)
        assert score > 0
    
    def test_search_empty_query(self, sample_index):
        """Test search with empty query."""
        searcher = LexicalSearcher(sample_index)
        
        results = searcher.search("!!!", top_k=2)
        # May return empty or minimal results
        assert isinstance(results, list)
    
    def test_search_with_boost(self, sample_index):
        """Test search with file reference boosting."""
        searcher = LexicalSearcher(sample_index)
        
        query = "Fix context.go and middleware handling"
        results = searcher.search_with_boost(query, top_k=2, boost_exact_refs=True)
        
        assert len(results) > 0
        # context.go should be in results
        paths = [chunk.file_path for chunk, score in results]
        assert "context.go" in paths or "middleware.go" in paths


class TestContextAssembler:
    """Tests for context assembly."""
    
    @pytest.fixture
    def assembler(self):
        """Create a context assembler."""
        return ContextAssembler(token_budget=1000)
    
    @pytest.fixture
    def sample_issue(self):
        """Create a sample GitHub issue."""
        return GitIssue(
            issue_id="123",
            title="Context lost after panic",
            description="When middleware panics, the request context is not cleaned up properly.",
            url="https://github.com/gin-gonic/gin/issues/123",
        )
    
    def test_assembler_creation(self, assembler):
        """Test ContextAssembler initialization."""
        assert assembler.token_budget == 1000
        assert assembler.issue_budget > 0
        assert assembler.code_budget > 0
    
    def test_token_estimation(self, assembler):
        """Test token estimation."""
        text = "Hello world this is a test"  # ~30 chars
        tokens = assembler.estimate_tokens(text)
        
        # Rough estimate: 30 / 4 = 7.5 ≈ 7 tokens
        assert 5 <= tokens <= 10
    
    def test_issue_truncation(self, assembler, sample_issue):
        """Test issue truncation to fit budget."""
        # Create a long description
        sample_issue.description = "x" * 10000  # Very long
        
        truncated = assembler.truncate_issue(sample_issue)
        
        # Should be truncated
        assert len(truncated) < len(sample_issue.description)
        assert truncated.startswith(f"ISSUE #{sample_issue.issue_id}")
    
    def test_package_extraction(self, assembler, sample_go_file):
        """Test extracting test directories from chunks."""
        chunk1 = FileChunk(
            file_path="context.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=[],
        )
        
        chunk2 = FileChunk(
            file_path="middleware/auth.go",
            package="middleware",
            content="package middleware",
            file_type=FileType.SOURCE,
            keywords=[],
        )
        
        dirs = assembler.extract_test_dirs([chunk1, chunk2])
        
        assert "./" in dirs
        assert "./middleware" in dirs
    
    def test_format_context(self, assembler, sample_issue, sample_go_file):
        """Test context formatting."""
        chunk = FileChunk(
            file_path="context.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=[],
        )
        
        context = assembler.format_context(sample_issue, [chunk], [])
        
        assert "GITHUB ISSUE" in context
        assert "RELEVANT SOURCE CODE" in context
        assert sample_issue.title in context
        assert "context.go" in context
    
    def test_get_test_files(self, assembler):
        """Test retrieving associated test files."""
        index = RepositoryIndex()
        
        source = FileChunk(
            file_path="context.go",
            package="main",
            content="source",
            file_type=FileType.SOURCE,
            keywords=[],
        )
        
        test = FileChunk(
            file_path="context_test.go",
            package="main",
            content="test",
            file_type=FileType.TEST,
            keywords=[],
        )
        
        index.add_chunk(source)
        index.add_chunk(test)
        
        test_files = assembler.get_test_files([source], index)
        
        assert len(test_files) == 1
        assert test_files[0].file_path == "context_test.go"


class TestRetrievalResult:
    """Tests for RetrievalResult data structure."""
    
    def test_retrieval_result_creation(self, sample_go_file):
        """Test creating a RetrievalResult."""
        from src.models.data_structures import RetrievalResult
        
        issue = GitIssue(
            issue_id="123",
            title="Test issue",
            description="Test description",
            url="",
        )
        
        chunk = FileChunk(
            file_path="test.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=[],
        )
        
        result = RetrievalResult(
            issue=issue,
            relevant_chunks=[chunk],
            modified_packages=["main"],
            context_text="test context",
            token_count=100,
        )
        
        assert result.issue == issue
        assert len(result.relevant_chunks) == 1
        assert result.token_count == 100
        assert result.modified_packages == ["main"]


class TestIntegration:
    """Integration tests for retrieval pipeline."""
    
    def test_end_to_end_retrieval(self, sample_go_file):
        """Test end-to-end retrieval pipeline."""
        # Create index
        index = RepositoryIndex()
        chunk = FileChunk(
            file_path="engine.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=["engine", "run", "context"],
        )
        index.add_chunk(chunk)
        
        # Create issue
        issue = GitIssue(
            issue_id="1",
            title="Engine panic recovery",
            description="The Engine doesn't properly handle panics in middleware",
            url="",
        )
        
        # Search
        searcher = LexicalSearcher(index)
        query = f"{issue.title}\n{issue.description}"
        results = searcher.search(query, top_k=5)
        
        assert len(results) > 0
        
        # Assemble context
        assembler = ContextAssembler(token_budget=5000)
        result = assembler.assemble(issue, results, index)
        
        assert result.issue == issue
        assert len(result.relevant_chunks) > 0
        assert result.token_count > 0
        assert "Engine" in result.context_text or "engine.go" in result.context_text
