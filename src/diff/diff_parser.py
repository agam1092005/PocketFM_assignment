"""Parser for SEARCH/REPLACE diff blocks from LLM output."""

import re
from typing import List, Optional, Tuple
from src.logger import setup_logger
from src.models.data_structures import PatchBlock

logger = setup_logger(__name__)


class DiffParseError(Exception):
    """Raised when diff parsing fails."""
    pass


class DiffParser:
    """Parse SEARCH/REPLACE blocks from LLM output."""
    
    # Regex patterns for parsing SEARCH/REPLACE blocks
    BLOCK_SEPARATOR = r"^---\s*$"
    SEARCH_HEADER = r"^SEARCH\s*:\s*$"
    REPLACE_HEADER = r"^REPLACE\s*:\s*$"
    
    @staticmethod
    def parse_blocks(output: str) -> List[PatchBlock]:
        """
        Parse SEARCH/REPLACE blocks from LLM output.
        
        Args:
            output: LLM output text
        
        Returns:
            List of PatchBlock objects
        
        Raises:
            DiffParseError: If parsing fails
        """
        logger.debug("Parsing SEARCH/REPLACE blocks...")
        
        blocks = []
        lines = output.split('\n')
        
        i = 0
        while i < len(lines):
            # Look for block separator
            if re.match(DiffParser.BLOCK_SEPARATOR, lines[i]):
                i += 1
                
                # Parse SEARCH block
                search_text = DiffParser._parse_section(lines, i, 'SEARCH')
                if search_text is None:
                    i += 1
                    continue
                
                i += len(search_text) + 2  # +2 for header and blank lines
                
                # Parse REPLACE block
                replace_text = DiffParser._parse_section(lines, i, 'REPLACE')
                if replace_text is None:
                    logger.warning("SEARCH without REPLACE block")
                    i += 1
                    continue
                
                # Create patch block
                block = PatchBlock(
                    search_text='\n'.join(search_text),
                    replace_text='\n'.join(replace_text),
                    is_valid=True
                )
                
                blocks.append(block)
                logger.debug(f"Parsed block: {len(block.search_text)} → {len(block.replace_text)} chars")
                
                i += len(replace_text) + 2
            else:
                i += 1
        
        if not blocks:
            raise DiffParseError("No SEARCH/REPLACE blocks found in LLM output")
        
        logger.info(f"✓ Parsed {len(blocks)} blocks")
        return blocks
    
    @staticmethod
    def _parse_section(lines: List[str], start_idx: int, section_name: str) -> Optional[List[str]]:
        """
        Parse a SEARCH or REPLACE section.
        
        Args:
            lines: All lines from output
            start_idx: Starting index
            section_name: 'SEARCH' or 'REPLACE'
        
        Returns:
            List of content lines or None if not found
        """
        # Look for section header
        for i in range(start_idx, min(start_idx + 5, len(lines))):
            if section_name in lines[i]:
                # Found header, collect content until next separator or end
                content = []
                j = i + 1
                
                while j < len(lines):
                    if re.match(DiffParser.BLOCK_SEPARATOR, lines[j]):
                        # Stop at separator
                        break
                    if any(x in lines[j] for x in ['SEARCH', 'REPLACE']) and j > i + 1:
                        # Stop if we hit another section header
                        break
                    
                    content.append(lines[j])
                    j += 1
                
                # Remove trailing empty lines
                while content and content[-1].strip() == '':
                    content.pop()
                
                return content if content else None
        
        return None
    
    @staticmethod
    def validate_blocks(blocks: List[PatchBlock]) -> Tuple[int, int]:
        """
        Validate parsed blocks.
        
        Args:
            blocks: List of PatchBlock objects
        
        Returns:
            Tuple of (valid_count, invalid_count)
        
        Raises:
            DiffParseError: If no valid blocks found
        """
        valid = 0
        invalid = 0
        
        for block in blocks:
            # Validate search text is not empty
            if not block.search_text or not block.search_text.strip():
                logger.warning("Block has empty SEARCH text")
                block.is_valid = False
                invalid += 1
                continue
            
            # Validate replace text is not empty
            if not block.replace_text or not block.replace_text.strip():
                logger.warning("Block has empty REPLACE text")
                block.is_valid = False
                invalid += 1
                continue
            
            # Valid block
            valid += 1
        
        if valid == 0:
            raise DiffParseError(f"No valid blocks found ({invalid} invalid)")
        
        logger.info(f"Validation: {valid} valid, {invalid} invalid")
        return valid, invalid
    
    @staticmethod
    def format_prompt_instruction() -> str:
        """
        Return the prompt instruction for LLM to use SEARCH/REPLACE format.
        
        Returns:
            Formatted instruction string
        """
        return """INSTRUCTIONS FOR GENERATING FIXES:

You MUST output your changes using the SEARCH/REPLACE format below.
Each SEARCH block must match EXACTLY one contiguous code block from the provided code.
Each REPLACE block must be the corrected version of that block.

Output format:
---
SEARCH:
[exact code block from provided code - must match exactly]

REPLACE:
[corrected code block]
---

Rules:
1. SEARCH text MUST match exactly (including indentation and whitespace)
2. REPLACE text MUST be valid Go code
3. Do NOT rewrite entire files - make surgical changes
4. Do NOT change function signatures without justification
5. Do NOT add new dependencies
6. Multiple blocks are allowed - separate each with "---"
7. Do NOT include markdown code fences (```)

Example format:
---
SEARCH:
func (c *Context) Panic(msg interface{}) {
    c.indexAborted = math.MaxInt8 / 2
}

REPLACE:
func (c *Context) Panic(msg interface{}) {
    c.indexAborted = math.MaxInt8 / 2
    c.mu.Lock()
    c.Keys = make(map[string]interface{})
    c.mu.Unlock()
}
---
"""
