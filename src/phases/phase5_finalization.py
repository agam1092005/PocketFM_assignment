"""Phase 5: Finalization - Generate PR summary and final artifact."""

import json
import re
from typing import Tuple, Optional
from src.logger import setup_logger
from src.models.data_structures import FinalArtifact, PRSummary, VerificationResult
from src.llm.ollama_client import OllamaClient, OllamaError
from src.utils import git_utils
from pathlib import Path

logger = setup_logger(__name__)


class FinalizationPhaseError(Exception):
    """Raised when Phase 5 finalization fails."""
    pass


def parse_diff_stats(diff: str) -> Tuple[int, int, int]:
    """
    Parse git diff to extract statistics.
    
    Args:
        diff: Full git diff output
    
    Returns:
        Tuple of (files_changed, lines_added, lines_removed)
    """
    files_changed = 0
    lines_added = 0
    lines_removed = 0
    
    # Parse diff header
    for line in diff.split('\n'):
        # Count file changes: diff --git a/file b/file
        if line.startswith('diff --git'):
            files_changed += 1
        
        # Count additions: +++ (but skip +++ index lines)
        elif line.startswith('+++') and not line.startswith('+++'):
            pass
        
        # Count line changes: +X,-Y format at end of hunks
        elif line.startswith('+') and not line.startswith('+++'):
            lines_added += 1
        
        elif line.startswith('-') and not line.startswith('---'):
            lines_removed += 1
    
    return files_changed, lines_added, lines_removed


def extract_modified_files(diff: str) -> list:
    """
    Extract list of modified file paths from diff.
    
    Args:
        diff: Full git diff output
    
    Returns:
        List of file paths
    """
    files = []
    
    for line in diff.split('\n'):
        # Match: diff --git a/path/to/file b/path/to/file
        match = re.match(r'diff --git a/(.*) b/\1', line)
        if match:
            files.append(match.group(1))
    
    return files


def generate_pr_summary(
    issue_title: str,
    issue_description: str,
    diff: str,
    files_modified: list,
    verification: Optional[VerificationResult] = None,
    use_ollama: bool = True
) -> PRSummary:
    """
    Generate PR summary using Ollama.
    
    Args:
        issue_title: Original issue title
        issue_description: Original issue description
        diff: Full git diff
        files_modified: List of modified files
        verification: Verification result (optional)
        use_ollama: Whether to use Ollama for generation
    
    Returns:
        PRSummary object
    
    Raises:
        FinalizationPhaseError: If generation fails
    """
    logger.info("Generating PR summary...")
    
    if not use_ollama:
        # Fallback: Generate summary without LLM
        logger.warning("Generating PR summary without LLM (fallback)...")
        
        title = f"Fix: {issue_title[:50]}"
        if len(title) > 72:
            title = title[:69] + "..."
        
        body = f"""
## Issue
{issue_description[:200]}

## Solution
This PR fixes the issue by modifying the following files:
- {', '.join(files_modified[:5])}

## Testing
The changes have been verified with syntax checks and unit tests.
"""
        
        return PRSummary(
            title=title,
            body=body.strip(),
            files_changed=len(files_modified),
            lines_added=0,
            lines_removed=0
        )
    
    # Use Ollama for generation
    try:
        llm = OllamaClient()
        
        # Construct PR generation prompt
        prompt = f"""Generate a concise GitHub PR title and body for this fix.

## Issue
Title: {issue_title}
Description: {issue_description[:300]}

## Changes
Modified files:
{chr(10).join(f'- {f}' for f in files_modified[:10])}

## Diff Summary
{diff[:500]}...

## Task
Generate ONLY:
1. A PR title (max 72 chars, starts with "Fix: " or "Feat: ")
2. A PR body (2-3 sentences explaining the fix)

Format your response as:
TITLE: [title here]
BODY: [body here]
"""
        
        logger.debug("Requesting PR summary from LLM...")
        try:
            response = llm.generate(prompt, timeout=120)
        except (OllamaError, Exception) as e:
            logger.warning(f"LLM generation failed: {e}, using fallback...")
            raise OllamaError(str(e))
        
        logger.debug(f"LLM response: {response[:200]}...")
        
        # Parse LLM response
        title = "Fix: Resolved issue"
        body = "This PR fixes the reported issue."
        
        for line in response.split('\n'):
            if line.startswith('TITLE:'):
                title = line.replace('TITLE:', '').strip()
                if len(title) > 72:
                    title = title[:69] + "..."
            elif line.startswith('BODY:'):
                body = line.replace('BODY:', '').strip()
        
        # Parse diff stats
        files_changed, lines_added, lines_removed = parse_diff_stats(diff)
        
        summary = PRSummary(
            title=title,
            body=body,
            files_changed=files_changed,
            lines_added=lines_added,
            lines_removed=lines_removed
        )
        
        logger.info(f"✓ Generated PR summary: {summary.title}")
        return summary
    
    except OllamaError as e:
        logger.warning(f"Ollama generation failed: {e}, using fallback...")
        return generate_pr_summary(
            issue_title,
            issue_description,
            diff,
            files_modified,
            verification,
            use_ollama=False
        )


def run_finalization_phase(
    repo_path: str,
    issue_id: str,
    issue_title: str,
    issue_description: str,
    verification: Optional[VerificationResult] = None,
    use_ollama: bool = True
) -> FinalArtifact:
    """
    Run Phase 5: Finalize and generate PR summary.
    
    Args:
        repo_path: Path to repository
        issue_id: GitHub issue ID
        issue_title: Original issue title
        issue_description: Original issue description
        verification: Verification result from Phase 4
        use_ollama: Whether to use Ollama for PR generation
    
    Returns:
        FinalArtifact object
    
    Raises:
        FinalizationPhaseError: If finalization fails
    """
    logger.info("=" * 60)
    logger.info("PHASE 5: FINALIZATION")
    logger.info("=" * 60)
    
    try:
        # 1. Capture git diff
        logger.info("Capturing git diff...")
        try:
            diff = git_utils.get_diff(repo_path)
            logger.info(f"Captured diff: {len(diff)} chars")
        except Exception as e:
            logger.warning(f"Failed to get diff: {e}")
            diff = ""
        
        # 2. Extract modified files
        files_modified = extract_modified_files(diff)
        logger.info(f"Modified files: {len(files_modified)}")
        if files_modified:
            logger.info(f"  {', '.join(files_modified[:5])}")
        
        # 3. Determine status
        if verification and verification.passed:
            status = "success"
        elif files_modified and diff:
            status = "partial"  # Partial fix applied
        else:
            status = "failed"
        
        # 4. Generate PR summary
        if status == "success":
            logger.info("Generating PR summary...")
            try:
                pr_summary = generate_pr_summary(
                    issue_title=issue_title,
                    issue_description=issue_description,
                    diff=diff,
                    files_modified=files_modified,
                    verification=verification,
                    use_ollama=use_ollama
                )
            except Exception as e:
                logger.warning(f"PR summary generation failed: {e}")
                pr_summary = None
        else:
            logger.info("Skipping PR summary generation because verification failed")
            pr_summary = None
        
        # 5. Create artifact
        artifact = FinalArtifact(
            issue_id=issue_id,
            status=status,
            files_modified=files_modified,
            diff=diff,
            pr_summary=pr_summary,
            verification=verification,
        )
        
        logger.info("=" * 60)
        logger.info("FINALIZATION COMPLETE")
        logger.info("=" * 60)
        logger.info(f"Status: {artifact.status}")
        logger.info(f"Files modified: {len(artifact.files_modified)}")
        
        if pr_summary:
            logger.info(f"PR Title: {pr_summary.title}")
            logger.info(f"PR Body: {pr_summary.body[:100]}...")
        
        return artifact
    
    except Exception as e:
        logger.error(f"✗ FINALIZATION ERROR: {e}", exc_info=True)
        raise FinalizationPhaseError(f"Finalization failed: {e}")


def save_artifact(
    artifact: FinalArtifact,
    output_path: str,
    repo_path: str
) -> str:
    """
    Save final artifact to JSON file.
    
    Args:
        artifact: FinalArtifact object
        output_path: Path to save JSON file
        repo_path: Repository path (for log file reference)
    
    Returns:
        Path to saved artifact file
    
    Raises:
        FinalizationPhaseError: If save fails
    """
    logger.info(f"Saving artifact to {output_path}...")
    
    try:
        # Create output directory
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Prepare artifact data
        artifact_data = {
            "issue_id": artifact.issue_id,
            "status": artifact.status,
            "files_modified": artifact.files_modified,
            "diff": artifact.diff,
            "pr_summary": None,
            "verification": None,
        }
        
        # Add PR summary if available
        if artifact.pr_summary:
            artifact_data["pr_summary"] = {
                "title": artifact.pr_summary.title,
                "body": artifact.pr_summary.body,
                "files_changed": artifact.pr_summary.files_changed,
                "lines_added": artifact.pr_summary.lines_added,
                "lines_removed": artifact.pr_summary.lines_removed,
            }
        
        # Add verification if available
        if artifact.verification:
            artifact_data["verification"] = {
                "passed": artifact.verification.passed,
                "syntax_ok": artifact.verification.syntax_ok,
                "tests_ok": artifact.verification.tests_ok,
                "retry_count": artifact.verification.retry_count,
                "linter_output": artifact.verification.linter_output[:100],
                "test_output": artifact.verification.test_output[:100],
            }
        
        # Write JSON
        with open(output_path, 'w') as f:
            json.dump(artifact_data, f, indent=2)
        
        logger.info(f"✓ Artifact saved: {output_path}")
        return output_path
    
    except Exception as e:
        logger.error(f"Failed to save artifact: {e}")
        raise FinalizationPhaseError(f"Failed to save artifact: {e}")

