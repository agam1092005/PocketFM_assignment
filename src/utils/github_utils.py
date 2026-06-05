"""GitHub utilities for parsing issues and fetching issue data."""

import re
import os
import requests
from typing import Tuple, Optional
from urllib.parse import urlparse


def parse_github_issue_url(url: str) -> Tuple[str, str, str]:
    """
    Parse a GitHub issue URL to extract owner, repo, and issue number.
    
    Args:
        url: GitHub issue URL (e.g., https://github.com/owner/repo/issues/123)
    
    Returns:
        Tuple of (owner, repo, issue_number)
    
    Raises:
        ValueError: If URL is not a valid GitHub issue URL
    """
    # Pattern: https://github.com/owner/repo/issues/number
    pattern = r"https?://github\.com/([^/]+)/([^/]+)/issues/(\d+)"
    match = re.match(pattern, url)
    
    if not match:
        raise ValueError(f"Invalid GitHub issue URL: {url}")
    
    owner, repo, issue_number = match.groups()
    return owner, repo, issue_number


def construct_repo_url(owner: str, repo: str) -> str:
    """Construct a repository URL from owner and repo name."""
    return f"https://github.com/{owner}/{repo}"


def construct_local_repo_path(owner: str, repo: str, base_path: str = "./repos") -> str:
    """Construct a local repository path from owner and repo name."""
    return os.path.join(base_path, owner, repo)


def fetch_github_issue(owner: str, repo: str, issue_number: str, token: Optional[str] = None) -> dict:
    """
    Fetch issue details from GitHub API.
    
    Args:
        owner: Repository owner
        repo: Repository name
        issue_number: Issue number
        token: GitHub API token (optional, for higher rate limits)
    
    Returns:
        Dictionary with issue data (title, body, etc.)
    
    Raises:
        requests.RequestException: If API call fails
        ValueError: If issue not found
    """
    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_number}"
    
    headers = {}
    if token:
        headers["Authorization"] = f"token {token}"
    
    response = requests.get(url, headers=headers, timeout=10)
    
    if response.status_code == 404:
        raise ValueError(f"Issue not found: {owner}/{repo}#{issue_number}")
    
    response.raise_for_status()
    
    issue_data = response.json()
    
    return {
        "id": issue_data.get("number"),
        "title": issue_data.get("title", ""),
        "description": issue_data.get("body", ""),
        "url": issue_data.get("html_url", ""),
        "labels": [label.get("name") for label in issue_data.get("labels", [])],
        "created_at": issue_data.get("created_at", ""),
        "updated_at": issue_data.get("updated_at", ""),
    }


def fetch_github_issue_safe(owner: str, repo: str, issue_number: str) -> Optional[dict]:
    """
    Safely fetch GitHub issue, with fallback for API failures.
    
    Returns None if API is unavailable, allowing the system to proceed
    with CLI-provided issue details.
    """
    token = os.getenv("GITHUB_TOKEN")
    
    try:
        return fetch_github_issue(owner, repo, issue_number, token)
    except Exception as e:
        # Log but don't fail - allow proceeding with manual issue details
        print(f"Warning: Could not fetch issue from GitHub API: {e}")
        return None
