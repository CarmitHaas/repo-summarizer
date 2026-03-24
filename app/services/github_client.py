import asyncio
import logging
import os
import re

import httpx

from app.errors import (
    GitHubAPIError,
    InvalidGitHubURLError,
    RepoAccessDeniedError,
    RepoNotFoundError,
)

logger = logging.getLogger(__name__)

GITHUB_URL_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/([^/\s?#]+)/([^/\s.?#]+)"
)

GITHUB_API_BASE = "https://api.github.com"
RAW_CONTENT_BASE = "https://raw.githubusercontent.com"


class GitHubClient:
    def __init__(self):
        self._token = os.environ.get("GITHUB_TOKEN")
        headers = {"Accept": "application/vnd.github+json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        self._client = httpx.AsyncClient(
            headers=headers,
            timeout=30.0,
            follow_redirects=True,
        )

    def parse_github_url(self, url: str) -> tuple[str, str]:
        """Extract owner and repo from a GitHub URL.

        Handles: trailing /, .git suffix, /tree/branch paths, www prefix, http/https.
        """
        url = url.strip()
        match = GITHUB_URL_PATTERN.match(url)
        if not match:
            raise InvalidGitHubURLError(
                f"Invalid GitHub URL format. Expected: https://github.com/{{owner}}/{{repo}}"
            )
        owner = match.group(1)
        repo = match.group(2)
        # Strip .git suffix if present
        if repo.endswith(".git"):
            repo = repo[:-4]
        return owner, repo

    async def get_repo_info(self, owner: str, repo: str) -> dict:
        """Fetch repository metadata. Raises on 404/403."""
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
        try:
            response = await self._client.get(url)
        except httpx.HTTPError as e:
            raise GitHubAPIError(f"Failed to fetch repository info: {e}")

        if response.status_code == 404:
            raise RepoNotFoundError(f"Repository not found: {owner}/{repo}")
        if response.status_code == 403:
            raise RepoAccessDeniedError(
                f"Repository is private or access is denied: {owner}/{repo}"
            )
        if response.status_code != 200:
            raise GitHubAPIError(
                f"GitHub API returned {response.status_code}: {response.text[:200]}"
            )
        return response.json()

    async def get_tree(self, owner: str, repo: str, branch: str) -> list[dict]:
        """Fetch the full recursive tree for a branch."""
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/git/trees/{branch}"
        try:
            response = await self._client.get(url, params={"recursive": "1"})
        except httpx.HTTPError as e:
            raise GitHubAPIError(f"Failed to fetch repository tree: {e}")

        if response.status_code != 200:
            raise GitHubAPIError(
                f"GitHub API returned {response.status_code} for tree: {response.text[:200]}"
            )

        data = response.json()
        if data.get("truncated"):
            logger.warning(
                "Tree was truncated by GitHub (repo has >100K entries). "
                "Working with partial tree."
            )
        return data.get("tree", [])

    async def _fetch_file_content(
        self, owner: str, repo: str, branch: str, path: str
    ) -> tuple[str, str | None]:
        """Fetch a single file's content. Returns (path, content) or (path, None) on failure."""
        if self._token:
            # Use Contents API with auth for better rate limits
            url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/contents/{path}"
            headers = {"Accept": "application/vnd.github.raw+json"}
            params = {"ref": branch}
        else:
            # Fall back to raw.githubusercontent.com
            url = f"{RAW_CONTENT_BASE}/{owner}/{repo}/{branch}/{path}"
            headers = {}
            params = {}

        try:
            response = await self._client.get(url, headers=headers, params=params)
            if response.status_code != 200:
                logger.warning(f"Failed to fetch {path}: HTTP {response.status_code}")
                return path, None
            # Decode with replacement to handle non-UTF-8 files
            content = response.content.decode("utf-8", errors="replace")
            return path, content
        except httpx.HTTPError as e:
            logger.warning(f"Failed to fetch {path}: {e}")
            return path, None

    async def fetch_files(
        self, owner: str, repo: str, branch: str, paths: list[str]
    ) -> dict[str, str]:
        """Fetch multiple files concurrently. Skips files that fail individually."""
        semaphore = asyncio.Semaphore(10)

        async def _fetch_with_semaphore(path: str):
            async with semaphore:
                return await self._fetch_file_content(owner, repo, branch, path)

        tasks = [_fetch_with_semaphore(p) for p in paths]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        contents = {}
        for result in results:
            if isinstance(result, Exception):
                logger.warning(f"File fetch failed with exception: {result}")
                continue
            path, content = result
            if content is not None:
                contents[path] = content

        return contents

    async def close(self):
        await self._client.aclose()
