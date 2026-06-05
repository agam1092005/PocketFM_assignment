"""File utilities for reading and processing Go files."""

import os
import re
from pathlib import Path
from typing import List, Set, Optional
from src.logger import setup_logger

logger = setup_logger(__name__)


def read_file(file_path: str) -> str:
    """
    Read a file and return its content.
    
    Args:
        file_path: Path to file
    
    Returns:
        File content as string
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except UnicodeDecodeError:
        logger.warning(f"Could not decode {file_path} as UTF-8, skipping")
        return ""
    except Exception as e:
        logger.error(f"Error reading {file_path}: {e}")
        return ""


def write_file(file_path: str, content: str) -> None:
    """
    Write content to a file.
    
    Args:
        file_path: Path to file
        content: Content to write
    """
    Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    logger.debug(f"Wrote {file_path}")


def find_go_files(repo_path: str) -> List[str]:
    """
    Find all .go files in a repository, excluding vendor and other dirs.
    
    Args:
        repo_path: Path to repository root
    
    Returns:
        List of relative file paths
    """
    go_files = []
    exclude_dirs = {'vendor', '.git', 'node_modules', 'build', 'dist', 'bin'}
    
    for root, dirs, files in os.walk(repo_path):
        # Remove excluded directories from dirs in-place (modifies traversal)
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        
        for file in files:
            if file.endswith('.go'):
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, repo_path)
                go_files.append(rel_path)
    
    logger.info(f"Found {len(go_files)} Go files in {repo_path}")
    return sorted(go_files)


def extract_package_name(file_content: str) -> Optional[str]:
    """
    Extract package name from Go file content.
    
    Args:
        file_content: Content of Go file
    
    Returns:
        Package name or None if not found
    """
    # Match: package <name>
    match = re.search(r'^\s*package\s+(\w+)', file_content, re.MULTILINE)
    if match:
        return match.group(1)
    return None


def extract_keywords(file_content: str, file_path: str) -> List[str]:
    """
    Extract keywords from Go file (function names, type names, imports).
    
    Args:
        file_content: Content of Go file
        file_path: Relative path to file
    
    Returns:
        List of keywords (normalized to lowercase for case-insensitive matching)
    """
    keywords = set()
    
    # Extract function names: func FuncName(...)
    func_matches = re.findall(r'func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)\s*\(', file_content)
    keywords.update(func_matches)
    
    # Extract type names: type TypeName struct/interface
    type_matches = re.findall(r'type\s+(\w+)\s+(?:struct|interface)', file_content)
    keywords.update(type_matches)
    
    # Extract imported package names
    import_block = re.search(r'import\s+\(([^)]*)\)', file_content, re.DOTALL)
    if import_block:
        imports = re.findall(r'(?:[\w]+\s+)?"([^"]+)"', import_block.group(1))
        keywords.update([imp.split('/')[-1] for imp in imports])
    
    # Add file name (without extension) as keyword
    file_name = Path(file_path).stem
    keywords.add(file_name)
    
    # Add package name if found
    package = extract_package_name(file_content)
    if package:
        keywords.add(package)
    
    # Normalize to lowercase for case-insensitive matching
    return [kw.lower() for kw in keywords]


def is_test_file(file_path: str) -> bool:
    """
    Check if a file is a test file.
    
    Args:
        file_path: Path to file
    
    Returns:
        True if file ends with _test.go
    """
    return file_path.endswith('_test.go')


def get_test_file_for_source(source_file: str) -> str:
    """
    Get corresponding test file for a source file.
    
    Args:
        source_file: Source file path (e.g., "gin.go")
    
    Returns:
        Test file path (e.g., "gin_test.go")
    """
    if source_file.endswith('.go') and not source_file.endswith('_test.go'):
        return source_file.replace('.go', '_test.go')
    return source_file


def is_go_file(file_path: str) -> bool:
    """
    Check if a file is a Go file.
    
    Args:
        file_path: Path to file
    
    Returns:
        True if file ends with .go
    """
    return file_path.endswith('.go')


def get_package_path(repo_path: str, file_path: str) -> str:
    """
    Get the Go import path for a file.
    
    Args:
        repo_path: Root of repository
        file_path: Relative path to file
    
    Returns:
        Import path (e.g., "github.com/gin-gonic/gin")
    """
    # For now, just return the directory of the file
    # In a real system, you'd read go.mod to get the module name
    file_dir = str(Path(file_path).parent)
    return file_dir if file_dir != '.' else ''


def get_import_path_from_go_mod(repo_path: str) -> Optional[str]:
    """
    Extract module name from go.mod file.
    
    Args:
        repo_path: Path to repository
    
    Returns:
        Module name (e.g., "github.com/gin-gonic/gin") or None
    """
    go_mod_path = os.path.join(repo_path, 'go.mod')
    if not os.path.exists(go_mod_path):
        return None
    
    content = read_file(go_mod_path)
    match = re.search(r'module\s+(\S+)', content)
    if match:
        return match.group(1)
    return None


def count_lines(file_content: str) -> int:
    """
    Count lines in file content.
    
    Args:
        file_content: File content
    
    Returns:
        Number of lines
    """
    return len(file_content.split('\n'))


def normalize_path(file_path: str) -> str:
    """
    Normalize a file path (handle cross-platform separators).
    
    Args:
        file_path: Path to normalize
    
    Returns:
        Normalized path (using forward slashes)
    """
    return file_path.replace('\\', '/')
