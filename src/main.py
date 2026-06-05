"""Main entry point for Agentic AIContributor."""

import sys
import argparse
from typing import Optional

from src.config import AppConfig, config
from src.logger import setup_logger, logger
from src.phases.phase0_preflight import run_preflight_checks, PreflightError
from src.phases.phase1_indexing import run_indexing_phase, IndexingPhaseError
from src.phases.phase2_retrieval import run_retrieval_phase, RetrievalPhaseError
from src.phases.phase3_modification import run_modification_phase, ModificationPhaseError
from src.phases.phase4_verification import run_verification_phase, VerificationPhaseError
from src.phases.phase5_finalization import run_finalization_phase, save_artifact, FinalizationPhaseError
from src.models.data_structures import GitIssue
from src.utils.github_utils import (
    parse_github_issue_url,
    construct_repo_url,
    construct_local_repo_path,
    fetch_github_issue_safe,
)

__version__ = "0.1.0"


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Agentic AI system for fixing open-source Go project issues",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process a GitHub issue URL
  python -m src.main --issue https://github.com/go-playground/validator/issues/661
  
  # Process with custom repository
  python -m src.main --repo-url https://github.com/custom/repo --issue-title "Fix bug" --issue-description "Description"
  
  # Skip Ollama verification
  python -m src.main --skip-ollama
        """
    )
    
    parser.add_argument(
        "--repo-url",
        default=None,
        help="Repository URL (default: extracted from --issue or gin-gonic/gin)"
    )
    
    parser.add_argument(
        "--local-repo-path",
        default=None,
        help="Local path to repository (default: ./repos/{org}/{repo})"
    )
    
    parser.add_argument(
        "--issue",
        type=str,
        default=None,
        help="GitHub issue URL (e.g., https://github.com/owner/repo/issues/123)"
    )
    
    parser.add_argument(
        "--issue-commit",
        type=str,
        default=None,
        help="Commit hash of the fix (will checkout parent)"
    )
    
    parser.add_argument(
        "--skip-ollama",
        action="store_true",
        help="Skip Ollama connection verification"
    )
    
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Logging level (default: INFO)"
    )
    
    parser.add_argument(
        "--issue-title",
        type=str,
        default=None,
        help="GitHub issue title (for Phase 2 testing)"
    )
    
    parser.add_argument(
        "--issue-description",
        type=str,
        default=None,
        help="GitHub issue description (for Phase 2 testing)"
    )
    
    parser.add_argument(
        "--phase",
        type=int,
        choices=[0, 1, 2, 3, 4, 5],
        default=5,
        help="Which phase to run (default: 5)"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version=f"Agentic AIContributor v{__version__}"
    )
    
    return parser.parse_args()


def main():
    """Main execution function."""
    # Parse arguments
    args = parse_arguments()
    
    # Setup logger with specified level
    logger.setLevel(args.log_level)
    
    logger.info(f"Agentic AIContributor v{__version__}")
    logger.info(f"Configuration: {config}")
    
    try:
        # Process --issue URL if provided
        repo_url = args.repo_url
        local_repo_path = args.local_repo_path
        issue_title = args.issue_title
        issue_description = args.issue_description
        issue_id = "test-issue"
        
        if args.issue:
            try:
                owner, repo, issue_number = parse_github_issue_url(args.issue)
                issue_id = issue_number
                
                # Set repo URL from issue URL if not explicitly provided
                if not repo_url:
                    repo_url = construct_repo_url(owner, repo)
                
                # Set local repo path if not explicitly provided
                if not local_repo_path:
                    local_repo_path = construct_local_repo_path(owner, repo)
                
                logger.info(f"Parsed issue URL: {owner}/{repo}#{issue_number}")
                
                # Try to fetch issue details from GitHub API
                if not issue_title or not issue_description:
                    logger.info("Fetching issue details from GitHub API...")
                    issue_data = fetch_github_issue_safe(owner, repo, issue_number)
                    
                    if issue_data:
                        issue_title = issue_data.get("title", "")
                        issue_description = issue_data.get("description", "")
                        logger.info(f"Fetched: {issue_title}")
                    else:
                        logger.warning(
                            "Could not fetch from GitHub API. "
                            "Please provide --issue-title and --issue-description"
                        )
                        if not issue_title or not issue_description:
                            logger.error("Missing issue title or description")
                            return 1
                
            except ValueError as e:
                logger.error(f"Invalid issue URL: {e}")
                return 1
        
        # Apply defaults if still not set
        if not repo_url:
            repo_url = "https://github.com/gin-gonic/gin"
        
        if not local_repo_path:
            local_repo_path = "./repos/gin"
        
        logger.info(f"Repository: {repo_url}")
        logger.info(f"Local path: {local_repo_path}")
        
        # Update config with parsed values
        config.repository.repo_url = repo_url
        config.repository.local_repo_path = local_repo_path
        
        # PHASE 0: Pre-flight checks
        repo_path = run_preflight_checks(
            config=config,
            issue_commit=args.issue_commit,
            verify_ollama=not args.skip_ollama
        )
        
        # PHASE 1: Repository indexing
        index = run_indexing_phase(repo_path)
        
        # Stop here if only Phase 0 & 1
        if args.phase <= 1:
            logger.info("\n" + "=" * 60)
            logger.info("READY FOR PHASE 2: ISSUE RETRIEVAL")
            logger.info("=" * 60)
            logger.info(f"Repository: {repo_path}")
            logger.info(f"Files indexed: {len(index.chunks)}")
            logger.info(f"Total lines: {index.stats()['total_lines']}")
            return 0
        
        # PHASE 2: Issue retrieval
        if args.phase >= 2:
            # Check if issue details are provided
            if not issue_title or not issue_description:
                logger.error(
                    "Phase 2 requires issue title and description. "
                    "Provide via --issue URL or --issue-title and --issue-description"
                )
                return 1
            
            # Create GitIssue object
            issue = GitIssue(
                issue_id=issue_id,
                title=issue_title,
                description=issue_description,
                url=args.issue or "",
            )
            
            # Run retrieval
            result = run_retrieval_phase(
                issue=issue,
                index=index,
                token_budget=config.system.context_budget_tokens
            )
            
            logger.info("\n" + "=" * 60)
            logger.info("RETRIEVAL RESULT")
            logger.info("=" * 60)
            logger.info(f"Relevant chunks: {len(result.relevant_chunks)}")
            logger.info(f"Modified packages: {result.modified_packages}")
            logger.info(f"Context tokens: {result.token_count}")
            
            # Print first 500 chars of context
            context_preview = result.context_text[:500]
            logger.info(f"\nContext preview:\n{context_preview}...")
            
            # Stop here if only Phase 2
            if args.phase <= 2:
                return 0
            
            # PHASE 3: Code modification
            if args.phase >= 3:
                try:
                    success, patches, llm_output = run_modification_phase(
                        result,
                        repo_path
                    )
                    
                    logger.info(f"\nGenerated {len(patches)} patches")
                    logger.info(f"LLM output preview:\n{llm_output[:300]}...")
                    
                except ModificationPhaseError as e:
                    logger.error(f"Modification failed: {e}")
                    return 1
                
                # Stop here if only Phase 3
                if args.phase <= 3:
                    return 0
                
                # PHASE 4: Verification loop
                if args.phase >= 4:
                    try:
                        verification = run_verification_phase(
                            repo_path,
                            modified_packages=result.modified_packages,
                            issue_description=issue.description,
                            max_retries=config.system.max_retries
                        )
                        
                        logger.info("\n" + "=" * 60)
                        logger.info("VERIFICATION RESULT")
                        logger.info("=" * 60)
                        logger.info(f"Syntax OK: {verification.syntax_ok}")
                        logger.info(f"Tests OK: {verification.tests_ok}")
                        logger.info(f"Overall: {'✓ PASSED' if verification.passed else '✗ FAILED'}")
                        logger.info(f"Retry count: {verification.retry_count}")
                        
                    except VerificationPhaseError as e:
                        logger.error(f"Verification failed: {e}")
                        return 1
                    
                    # Stop here if only Phase 4
                    if args.phase <= 4:
                        return 0
                    
                    # PHASE 5: Finalization
                    if args.phase >= 5:
                        try:
                            artifact = run_finalization_phase(
                                repo_path=repo_path,
                                issue_id=issue.issue_id,
                                issue_title=issue.title,
                                issue_description=issue.description,
                                verification=verification,
                                use_ollama=not args.skip_ollama
                            )
                            
                            logger.info("\n" + "=" * 60)
                            logger.info("FINALIZATION RESULT")
                            logger.info("=" * 60)
                            logger.info(f"Status: {artifact.status}")
                            logger.info(f"Files modified: {len(artifact.files_modified)}")
                            
                            if artifact.pr_summary:
                                logger.info(f"PR Title: {artifact.pr_summary.title}")
                                logger.info(f"Lines added: {artifact.pr_summary.lines_added}")
                                logger.info(f"Lines removed: {artifact.pr_summary.lines_removed}")
                            
                            # Save artifact to JSON
                            artifact_filename = "final_artifact.json" if artifact.status == "success" else "failed_artifact.json"
                            artifact_path = f"./artifacts/{artifact_filename}"
                            saved_path = save_artifact(artifact, artifact_path, repo_path)
                            logger.info(f"Artifact saved to: {saved_path}")
                            
                            logger.info("\n" + "=" * 60)
                            logger.info("AGENTIC SYSTEM COMPLETE")
                            logger.info("=" * 60)
                            logger.info(f"Issue: {issue.title}")
                            logger.info(f"Status: {artifact.status}")
                            if artifact.status == "success":
                                logger.info("Ready for PR submission")
                            else:
                                logger.info("Not ready for PR submission due to verification failure")
                            
                            
                        except FinalizationPhaseError as e:
                            logger.error(f"Finalization failed: {e}")
                            return 1
            
            return 0
        
        return 0
    
    except PreflightError as e:
        logger.error(f"Pre-flight check failed: {e}")
        return 1
    
    except IndexingPhaseError as e:
        logger.error(f"Indexing phase failed: {e}")
        return 1
    
    except RetrievalPhaseError as e:
        logger.error(f"Retrieval phase failed: {e}")
        return 1
    
    except ModificationPhaseError as e:
        logger.error(f"Modification phase failed: {e}")
        return 1
    
    except VerificationPhaseError as e:
        logger.error(f"Verification phase failed: {e}")
        return 1
    
    except FinalizationPhaseError as e:
        logger.error(f"Finalization phase failed: {e}")
        return 1
    
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
