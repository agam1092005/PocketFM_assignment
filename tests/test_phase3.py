"""Tests for Phase 3: Code Modification."""

import pytest
import tempfile
from pathlib import Path

from src.diff.diff_parser import DiffParser, DiffParseError
from src.diff.patch_applier import PatchApplier, PatchApplyError
from src.models.data_structures import PatchBlock


class TestDiffParser:
    """Tests for diff parser."""
    
    def test_parse_simple_block(self):
        """Test parsing a simple SEARCH/REPLACE block."""
        output = """---
SEARCH:
func Foo() {
    return 1
}

REPLACE:
func Foo() {
    return 2
}
---
"""
        blocks = DiffParser.parse_blocks(output)
        
        assert len(blocks) == 1
        assert "Foo()" in blocks[0].search_text
        assert "return 1" in blocks[0].search_text
        assert "return 2" in blocks[0].replace_text
    
    def test_parse_multiple_blocks(self):
        """Test parsing multiple SEARCH/REPLACE blocks."""
        output = """---
SEARCH:
func Foo() {
    return 1
}

REPLACE:
func Foo() {
    return 2
}
---
---
SEARCH:
func Bar() {
    x := 0
}

REPLACE:
func Bar() {
    x := 1
}
---
"""
        blocks = DiffParser.parse_blocks(output)
        
        assert len(blocks) == 2
        assert "Foo()" in blocks[0].search_text
        assert "Bar()" in blocks[1].search_text
    
    def test_parse_with_markdown_fences(self):
        """Test parsing blocks with markdown code fences (should work)."""
        output = """---
SEARCH:
func Test() {
    return 1
}

REPLACE:
func Test() {
    return 2
}
---
"""
        blocks = DiffParser.parse_blocks(output)
        
        assert len(blocks) >= 1
    
    def test_parse_empty_search(self):
        """Test that empty SEARCH text raises error."""
        output = """---
SEARCH:

REPLACE:
func Foo() {}
---
"""
        with pytest.raises(DiffParseError):
            blocks = DiffParser.parse_blocks(output)
            DiffParser.validate_blocks(blocks)
    
    def test_parse_no_blocks(self):
        """Test parsing output with no SEARCH/REPLACE blocks."""
        output = "Just some random text without any blocks"
        
        with pytest.raises(DiffParseError):
            DiffParser.parse_blocks(output)
    
    def test_validate_valid_block(self):
        """Test validating a valid block."""
        block = PatchBlock(
            search_text="func Foo() {}",
            replace_text="func Foo() { return 1 }",
            is_valid=True
        )
        
        # Should not raise
        valid, invalid = DiffParser.validate_blocks([block])
        
        assert valid == 1
        assert invalid == 0
    
    def test_format_prompt_instruction(self):
        """Test prompt instruction formatting."""
        instruction = DiffParser.format_prompt_instruction()
        
        assert "SEARCH/REPLACE" in instruction
        assert "SEARCH:" in instruction
        assert "REPLACE:" in instruction
        assert "---" in instruction


class TestPatchApplier:
    """Tests for patch applier."""
    
    @pytest.fixture
    def temp_repo(self):
        """Create a temporary repository."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a Go file
            go_file = Path(tmpdir) / "test.go"
            go_file.write_text("""package main

func Foo() {
    return 1
}

func Bar() {
    x := 0
}
""")
            yield tmpdir
    
    def test_find_search_text(self, temp_repo):
        """Test finding files containing search text."""
        applier = PatchApplier(temp_repo)
        
        files = applier.find_search_text_in_files("func Foo()")
        
        assert len(files) > 0
        assert any("test.go" in f for f in files)
    
    def test_find_search_text_not_found(self, temp_repo):
        """Test searching for non-existent text."""
        applier = PatchApplier(temp_repo)
        
        files = applier.find_search_text_in_files("nonexistent code")
        
        assert len(files) == 0
    
    def test_apply_single_patch(self, temp_repo):
        """Test applying a single patch."""
        applier = PatchApplier(temp_repo)
        
        patch = PatchBlock(
            search_text="return 1",
            replace_text="return 2",
            is_valid=True
        )
        
        success, message = applier.apply_patch(patch)
        
        assert success is True
        assert "test.go" in message
        
        # Verify file was modified
        go_file = Path(temp_repo) / "test.go"
        content = go_file.read_text()
        
        assert "return 2" in content
        assert "return 1" not in content
    
    def test_apply_patch_not_found(self, temp_repo):
        """Test applying patch with search text not found."""
        applier = PatchApplier(temp_repo)
        
        patch = PatchBlock(
            search_text="nonexistent code",
            replace_text="new code",
            is_valid=True
        )
        
        success, message = applier.apply_patch(patch)
        
        assert success is False
        assert "not found" in message
    
    def test_apply_multiple_patches(self, temp_repo):
        """Test applying multiple patches."""
        applier = PatchApplier(temp_repo)
        
        patches = [
            PatchBlock(
                search_text="return 1",
                replace_text="return 2",
                is_valid=True
            ),
            PatchBlock(
                search_text="x := 0",
                replace_text="x := 1",
                is_valid=True
            ),
        ]
        
        successful, failed = applier.apply_patches(patches)
        
        assert successful == 2
        assert failed == 0
        
        # Verify file was modified
        go_file = Path(temp_repo) / "test.go"
        content = go_file.read_text()
        
        assert "return 2" in content
        assert "x := 1" in content
    
    def test_get_modified_files(self, temp_repo):
        """Test getting list of modified files."""
        applier = PatchApplier(temp_repo)
        
        patch = PatchBlock(
            search_text="func Foo()",
            replace_text="// Modified\nfunc Foo()",
            is_valid=True
        )
        
        applier.apply_patch(patch)
        
        modified = applier.get_modified_files()
        
        assert len(modified) > 0
    
    def test_get_patch_summary(self, temp_repo):
        """Test generating patch summary."""
        applier = PatchApplier(temp_repo)
        
        patch = PatchBlock(
            search_text="return 1",
            replace_text="return 2\nreturn 3",
            is_valid=True
        )
        
        applier.apply_patch(patch)
        
        summary = applier.get_patch_summary()
        
        assert "test.go" in summary
        assert "Patches applied" in summary


class TestPatchBlock:
    """Tests for PatchBlock data structure."""
    
    def test_create_patch_block(self):
        """Test creating a patch block."""
        block = PatchBlock(
            search_text="old code",
            replace_text="new code",
            file_path="test.go",
            is_valid=True
        )
        
        assert block.search_text == "old code"
        assert block.replace_text == "new code"
        assert block.file_path == "test.go"
        assert block.is_valid is True


class TestIntegration:
    """Integration tests for modification phase."""
    
    def test_end_to_end_parsing_and_applying(self):
        """Test end-to-end parsing and applying."""
        # Create LLM-like output
        llm_output = """---
SEARCH:
x := 0

REPLACE:
x := 1
---
"""
        
        # Parse
        blocks = DiffParser.parse_blocks(llm_output)
        assert len(blocks) == 1
        
        # Validate
        valid, invalid = DiffParser.validate_blocks(blocks)
        assert valid == 1
        
        # Create temp repo
        with tempfile.TemporaryDirectory() as tmpdir:
            go_file = Path(tmpdir) / "test.go"
            go_file.write_text("x := 0\ny := 1\n")
            
            # Apply
            applier = PatchApplier(tmpdir)
            successful, failed = applier.apply_patches(blocks)
            
            assert successful == 1
            assert failed == 0
            
            # Verify
            content = go_file.read_text()
            assert "x := 1" in content
