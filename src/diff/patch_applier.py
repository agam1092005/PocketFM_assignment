"""Apply SEARCH/REPLACE patches to repository files."""

from typing import List, Tuple, Dict
from pathlib import Path
from src.logger import setup_logger
from src.models.data_structures import PatchBlock
from src.utils import file_utils

logger = setup_logger(__name__)


class PatchApplyError(Exception):
    """Raised when patch application fails."""
    pass


class PatchApplier:
    """Apply SEARCH/REPLACE patches to files."""
    
    def __init__(self, repo_path: str):
        """
        Initialize patch applier.
        
        Args:
            repo_path: Path to repository
        """
        self.repo_path = repo_path
        self.applied_patches: Dict[str, List[PatchBlock]] = {}
        self.failed_patches: List[Tuple[PatchBlock, str]] = []
    
    def find_search_text_in_files(
        self,
        search_text: str
    ) -> List[str]:
        """
        Find which files contain the search text.
        
        Args:
            search_text: Text to search for
        
        Returns:
            List of file paths containing the text
        """
        matching_files = []
        
        # Find all Go files
        go_files = file_utils.find_go_files(self.repo_path)
        
        for file_path in go_files:
            full_path = f"{self.repo_path}/{file_path}"
            content = file_utils.read_file(full_path)
            
            if search_text in content:
                matching_files.append(file_path)
        
        return matching_files
    
    def apply_patch(
        self,
        patch: PatchBlock,
        target_files: List[str] = None
    ) -> Tuple[bool, str]:
        """
        Apply a single SEARCH/REPLACE patch.
        
        Args:
            patch: PatchBlock with search and replace text
            target_files: Optional list of files to search in
        
        Returns:
            Tuple of (success, message)
        """
        logger.debug(
            f"Applying patch: {len(patch.search_text)} → "
            f"{len(patch.replace_text)} chars"
        )
        
        # Find files containing search text
        if target_files:
            matching_files = [
                f for f in target_files
                if file_utils.read_file(f"{self.repo_path}/{f}").find(
                    patch.search_text
                ) >= 0
            ]
        else:
            matching_files = self.find_search_text_in_files(patch.search_text)
        
        if not matching_files:
            error = f"SEARCH text not found in any file"
            logger.error(f"✗ {error}")
            self.failed_patches.append((patch, error))
            return False, error
        
        if len(matching_files) > 1:
            logger.warning(
                f"Found in {len(matching_files)} files, using first: "
                f"{matching_files[0]}"
            )
        
        file_path = matching_files[0]
        full_path = f"{self.repo_path}/{file_path}"
        
        try:
            # Read current content
            content = file_utils.read_file(full_path)
            
            # Check if search text is present
            if patch.search_text not in content:
                error = f"SEARCH text not found in {file_path}"
                logger.error(f"✗ {error}")
                self.failed_patches.append((patch, error))
                return False, error
            
            # Replace search with replace (first occurrence)
            new_content = content.replace(patch.search_text, patch.replace_text, 1)
            
            # Verify replacement happened
            if new_content == content:
                error = f"Replacement had no effect in {file_path}"
                logger.error(f"✗ {error}")
                self.failed_patches.append((patch, error))
                return False, error
            
            # Write updated content
            file_utils.write_file(full_path, new_content)
            
            logger.info(f"✓ Applied patch to {file_path}")
            
            # Track applied patch
            if file_path not in self.applied_patches:
                self.applied_patches[file_path] = []
            self.applied_patches[file_path].append(patch)
            
            return True, f"Applied to {file_path}"
        
        except Exception as e:
            error = f"Error applying patch to {file_path}: {str(e)}"
            logger.error(f"✗ {error}")
            self.failed_patches.append((patch, error))
            return False, error
    
    def apply_patches(
        self,
        patches: List[PatchBlock],
        target_files: List[str] = None
    ) -> Tuple[int, int]:
        """
        Apply multiple patches.
        
        Args:
            patches: List of PatchBlocks
            target_files: Optional list of files to search in
        
        Returns:
            Tuple of (successful, failed)
        
        Raises:
            PatchApplyError: If any critical error occurs
        """
        logger.info(f"Applying {len(patches)} patches...")
        
        successful = 0
        failed = 0
        
        for i, patch in enumerate(patches, 1):
            logger.info(f"Patch {i}/{len(patches)}")
            
            success, message = self.apply_patch(patch, target_files)
            
            if success:
                successful += 1
                logger.info(f"  {message}")
            else:
                failed += 1
                logger.warning(f"  {message}")
        
        logger.info(
            f"✓ Patches applied: {successful} successful, {failed} failed"
        )
        
        return successful, failed
    
    def get_modified_files(self) -> List[str]:
        """
        Get list of files that were modified.
        
        Returns:
            List of relative file paths
        """
        return list(self.applied_patches.keys())
    
    def get_patch_summary(self) -> str:
        """
        Get summary of applied patches.
        
        Returns:
            Formatted summary string
        """
        lines = []
        
        for file_path, patches in self.applied_patches.items():
            lines.append(f"File: {file_path}")
            lines.append(f"  Patches applied: {len(patches)}")
            
            for patch in patches:
                search_lines = len(patch.search_text.split('\n'))
                replace_lines = len(patch.replace_text.split('\n'))
                lines.append(
                    f"    • {search_lines} lines → {replace_lines} lines"
                )
        
        return '\n'.join(lines)
