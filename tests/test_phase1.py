"""Tests for Phase 1: Repository Indexing."""

import os
import tempfile
from pathlib import Path
import pytest

from src.utils import file_utils
from src.models.data_structures import FileChunk, FileType, RepositoryIndex
from src.indexer.repository_indexer import index_file, classify_file_type


class TestFileUtils:
    """Tests for file utilities."""
    
    def test_extract_package_name(self, sample_go_file):
        """Test package name extraction."""
        package = file_utils.extract_package_name(sample_go_file)
        assert package == "main"
    
    def test_extract_package_name_not_found(self):
        """Test package name extraction when not found."""
        content = "// Just a comment"
        package = file_utils.extract_package_name(content)
        assert package is None
    
    def test_extract_keywords(self, sample_go_file):
        """Test keyword extraction."""
        keywords = file_utils.extract_keywords(sample_go_file, "main.go")
        
        # Should extract function names
        assert "newengine" in keywords or "engine" in keywords
        assert "main" in keywords
    
    def test_is_test_file(self):
        """Test test file detection."""
        assert file_utils.is_test_file("main_test.go") is True
        assert file_utils.is_test_file("main.go") is False
        assert file_utils.is_test_file("helpers_test.go") is True
    
    def test_is_go_file(self):
        """Test Go file detection."""
        assert file_utils.is_go_file("main.go") is True
        assert file_utils.is_go_file("main.py") is False
        assert file_utils.is_go_file("test_test.go") is True
    
    def test_count_lines(self, sample_go_file):
        """Test line counting."""
        lines = file_utils.count_lines(sample_go_file)
        assert lines > 0
        assert lines == len(sample_go_file.split('\n'))


class TestClassifyFileType:
    """Tests for file type classification."""
    
    def test_classify_source_file(self, sample_go_file):
        """Test source file classification."""
        file_type = classify_file_type("main.go", sample_go_file)
        assert file_type == FileType.SOURCE
    
    def test_classify_test_file(self, sample_test_file):
        """Test test file classification."""
        file_type = classify_file_type("main_test.go", sample_test_file)
        assert file_type == FileType.TEST
    
    def test_classify_vendor_file(self):
        """Test vendor file classification."""
        file_type = classify_file_type("vendor/somelib/lib.go", "package lib")
        assert file_type == FileType.VENDOR


class TestFileChunk:
    """Tests for FileChunk data structure."""
    
    def test_file_chunk_creation(self, sample_go_file):
        """Test FileChunk creation."""
        chunk = FileChunk(
            file_path="main.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=["engine", "run"],
        )
        
        assert chunk.file_path == "main.go"
        assert chunk.package == "main"
        assert chunk.line_count > 0
        assert chunk.size_bytes > 0


class TestRepositoryIndex:
    """Tests for RepositoryIndex data structure."""
    
    def test_index_creation(self):
        """Test index creation."""
        index = RepositoryIndex()
        assert len(index.chunks) == 0
        assert len(index.keyword_index) == 0
    
    def test_add_chunk(self, sample_go_file):
        """Test adding chunks to index."""
        index = RepositoryIndex()
        chunk = FileChunk(
            file_path="main.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=["engine", "run"],
        )
        
        index.add_chunk(chunk)
        
        assert "main.go" in index.chunks
        assert "engine" in index.keyword_index
        assert "main.go" in index.keyword_index["engine"]
    
    def test_get_chunk(self, sample_go_file):
        """Test retrieving chunk from index."""
        index = RepositoryIndex()
        chunk = FileChunk(
            file_path="main.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=["engine"],
        )
        
        index.add_chunk(chunk)
        retrieved = index.get_chunk("main.go")
        
        assert retrieved is not None
        assert retrieved.file_path == "main.go"
    
    def test_find_by_keyword(self, sample_go_file):
        """Test finding chunks by keyword."""
        index = RepositoryIndex()
        chunk1 = FileChunk(
            file_path="main.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=["engine", "run"],
        )
        chunk2 = FileChunk(
            file_path="middleware.go",
            package="main",
            content="// middleware",
            file_type=FileType.SOURCE,
            keywords=["handler"],
        )
        
        index.add_chunk(chunk1)
        index.add_chunk(chunk2)
        
        results = index.find_by_keyword("engine")
        assert len(results) == 1
        assert results[0].file_path == "main.go"
    
    def test_index_stats(self, sample_go_file):
        """Test index statistics."""
        index = RepositoryIndex()
        chunk = FileChunk(
            file_path="main.go",
            package="main",
            content=sample_go_file,
            file_type=FileType.SOURCE,
            keywords=["engine", "run"],
        )
        
        index.add_chunk(chunk)
        stats = index.stats()
        
        assert stats["total_files"] == 1
        assert stats["total_lines"] > 0
        assert stats["total_keywords"] == 2
