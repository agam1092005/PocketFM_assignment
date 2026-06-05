"""Process execution utilities."""

import subprocess
from typing import Tuple, Optional
from src.logger import setup_logger

logger = setup_logger(__name__)


class ProcessError(Exception):
    """Raised when a process execution fails."""
    pass


def run_command(
    *args: str,
    cwd: Optional[str] = None,
    timeout: int = 30,
    check: bool = False
) -> Tuple[int, str, str]:
    """
    Execute a command and return the result.
    
    Args:
        *args: Command arguments
        cwd: Working directory
        timeout: Timeout in seconds
        check: If True, raise on non-zero exit code
    
    Returns:
        Tuple of (exit_code, stdout, stderr)
    
    Raises:
        ProcessError: If check=True and exit code is non-zero
    """
    try:
        result = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        
        if check and result.returncode != 0:
            raise ProcessError(
                f"Command failed with exit code {result.returncode}: {' '.join(args)}\n"
                f"stderr: {result.stderr}"
            )
        
        return result.returncode, result.stdout, result.stderr
    
    except subprocess.TimeoutExpired:
        raise ProcessError(f"Command timed out: {' '.join(args)}")
    except FileNotFoundError:
        raise ProcessError(f"Command not found: {args[0]}")


def run_go_fmt(repo_path: str, file_path: Optional[str] = None) -> Tuple[bool, str]:
    """
    Run go fmt on a file or all files.
    
    Args:
        repo_path: Path to repository
        file_path: Optional specific file path (relative to repo)
    
    Returns:
        Tuple of (success, output)
    """
    logger.info("Running gofmt...")
    
    if file_path:
        cmd_args = ("gofmt", "-w", file_path)
    else:
        cmd_args = ("gofmt", "-w", ".")
    
    try:
        exit_code, stdout, stderr = run_command(*cmd_args, cwd=repo_path, timeout=60)
        success = exit_code == 0
        output = stderr if stderr else stdout
        
        if success:
            logger.info("gofmt passed")
        else:
            logger.warning(f"gofmt failed: {output}")
        
        return success, output
    
    except ProcessError as e:
        logger.error(f"gofmt error: {e}")
        return False, str(e)


def run_golangci_lint(repo_path: str) -> Tuple[bool, str]:
    """
    Run golangci-lint on repository.
    
    Args:
        repo_path: Path to repository
    
    Returns:
        Tuple of (success, output)
    """
    if not check_command_exists("golangci-lint"):
        logger.info("golangci-lint not found, falling back to go vet...")
        try:
            exit_code, stdout, stderr = run_command(
                "go", "vet", "./...",
                cwd=repo_path,
                timeout=120
            )
            success = exit_code == 0
            output = stderr if stderr else stdout
            if success:
                logger.info("go vet passed")
            else:
                logger.warning(f"go vet found issues: {output[:200]}...")
            return success, output
        except ProcessError as e:
            logger.error(f"go vet error: {e}")
            return False, str(e)
            
    logger.info("Running golangci-lint...")
    
    try:
        exit_code, stdout, stderr = run_command(
            "golangci-lint", "run",
            cwd=repo_path,
            timeout=120
        )
        
        success = exit_code == 0
        output = stdout if stdout else stderr
        
        if success:
            logger.info("golangci-lint passed")
        else:
            logger.warning(f"golangci-lint found issues: {output[:200]}...")
        
        return success, output
    
    except ProcessError as e:
        logger.error(f"golangci-lint error: {e}")
        return False, str(e)


def run_go_test(repo_path: str, packages: Optional[list] = None) -> Tuple[bool, str]:
    """
    Run go test on specified packages.
    
    Args:
        repo_path: Path to repository
        packages: Optional list of packages (e.g., ["./package1", "./package2"])
    
    Returns:
        Tuple of (success, output)
    """
    logger.info("Running go test...")
    
    if packages:
        targets = " ".join(packages)
        logger.info(f"Testing packages: {targets}")
        cmd_args = ("go", "test", "-v") + tuple(packages)
    else:
        logger.info("Testing all packages")
        cmd_args = ("go", "test", "-v", "./...")
    
    try:
        exit_code, stdout, stderr = run_command(*cmd_args, cwd=repo_path, timeout=300)
        
        success = exit_code == 0
        output = stdout if stdout else stderr
        
        if success:
            logger.info("go test passed")
        else:
            logger.warning(f"go test failed: {output[:200]}...")
        
        return success, output
    
    except ProcessError as e:
        logger.error(f"go test error: {e}")
        return False, str(e)


def run_go_build(repo_path: str) -> Tuple[bool, str]:
    """
    Run go build to check for compilation errors.
    
    Args:
        repo_path: Path to repository
    
    Returns:
        Tuple of (success, output)
    """
    logger.info("Running go build...")
    
    try:
        exit_code, stdout, stderr = run_command(
            "go", "build", "./...",
            cwd=repo_path,
            timeout=120
        )
        
        success = exit_code == 0
        output = stderr if stderr else stdout
        
        if success:
            logger.info("go build passed")
        else:
            logger.warning(f"go build failed: {output[:200]}...")
        
        return success, output
    
    except ProcessError as e:
        logger.error(f"go build error: {e}")
        return False, str(e)


def check_command_exists(command: str) -> bool:
    """
    Check if a command exists in PATH.
    
    Args:
        command: Command name
    
    Returns:
        True if command exists, False otherwise
    """
    try:
        exit_code, _, _ = run_command("which", command, timeout=5)
        return exit_code == 0
    except ProcessError:
        return False
