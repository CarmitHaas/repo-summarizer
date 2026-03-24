import pytest

from app.services.github_client import GitHubClient
from app.errors import (
    InvalidGitHubURLError,
    RepoNotFoundError,
    RepoAccessDeniedError,
    GitHubAPIError,
)


class TestParseGitHubURL:
    def setup_method(self):
        self.client = GitHubClient()

    def test_standard_url(self):
        owner, repo = self.client.parse_github_url("https://github.com/psf/requests")
        assert owner == "psf"
        assert repo == "requests"

    def test_url_with_trailing_slash(self):
        owner, repo = self.client.parse_github_url("https://github.com/psf/requests/")
        assert owner == "psf"
        assert repo == "requests"

    def test_url_with_git_suffix(self):
        owner, repo = self.client.parse_github_url("https://github.com/psf/requests.git")
        assert owner == "psf"
        assert repo == "requests"

    def test_url_with_tree_path(self):
        owner, repo = self.client.parse_github_url(
            "https://github.com/psf/requests/tree/main/src"
        )
        assert owner == "psf"
        assert repo == "requests"

    def test_url_with_www(self):
        owner, repo = self.client.parse_github_url("https://www.github.com/psf/requests")
        assert owner == "psf"
        assert repo == "requests"

    def test_url_with_http(self):
        owner, repo = self.client.parse_github_url("http://github.com/psf/requests")
        assert owner == "psf"
        assert repo == "requests"

    def test_url_with_query_params(self):
        owner, repo = self.client.parse_github_url(
            "https://github.com/bregman-arie/devops-exercises?tab=readme-ov-file#system-design"
        )
        assert owner == "bregman-arie"
        assert repo == "devops-exercises"

    def test_url_with_fragment_only(self):
        owner, repo = self.client.parse_github_url(
            "https://github.com/psf/requests#readme"
        )
        assert owner == "psf"
        assert repo == "requests"

    def test_invalid_url_random_string(self):
        with pytest.raises(InvalidGitHubURLError):
            self.client.parse_github_url("not-a-url")

    def test_invalid_url_other_domain(self):
        with pytest.raises(InvalidGitHubURLError):
            self.client.parse_github_url("https://gitlab.com/user/repo")

    def test_invalid_url_missing_repo(self):
        with pytest.raises(InvalidGitHubURLError):
            self.client.parse_github_url("https://github.com/psf")

    def test_invalid_url_empty(self):
        with pytest.raises(InvalidGitHubURLError):
            self.client.parse_github_url("")


@pytest.mark.asyncio
class TestGetRepoInfo:
    async def test_successful_fetch(self, respx_mock, mock_repo_info):
        respx_mock.get("https://api.github.com/repos/psf/requests").mock(
            return_value=__import__("httpx").Response(200, json=mock_repo_info)
        )
        client = GitHubClient()
        info = await client.get_repo_info("psf", "requests")
        assert info["default_branch"] == "main"

    async def test_repo_not_found(self, respx_mock):
        respx_mock.get("https://api.github.com/repos/fake/nonexistent").mock(
            return_value=__import__("httpx").Response(404, json={"message": "Not Found"})
        )
        client = GitHubClient()
        with pytest.raises(RepoNotFoundError):
            await client.get_repo_info("fake", "nonexistent")

    async def test_repo_access_denied(self, respx_mock):
        respx_mock.get("https://api.github.com/repos/private/repo").mock(
            return_value=__import__("httpx").Response(403, json={"message": "Forbidden"})
        )
        client = GitHubClient()
        with pytest.raises(RepoAccessDeniedError):
            await client.get_repo_info("private", "repo")


@pytest.mark.asyncio
class TestGetTree:
    async def test_successful_tree_fetch(self, respx_mock, small_tree_entries):
        respx_mock.get(
            "https://api.github.com/repos/psf/requests/git/trees/main",
            params={"recursive": "1"},
        ).mock(
            return_value=__import__("httpx").Response(
                200, json={"tree": small_tree_entries, "truncated": False}
            )
        )
        client = GitHubClient()
        entries = await client.get_tree("psf", "requests", "main")
        assert len(entries) == len(small_tree_entries)

    async def test_tree_fetch_handles_truncation(self, respx_mock):
        respx_mock.get(
            "https://api.github.com/repos/big/repo/git/trees/main",
            params={"recursive": "1"},
        ).mock(
            return_value=__import__("httpx").Response(
                200, json={"tree": [{"path": "README.md", "type": "blob", "size": 100, "sha": "x"}], "truncated": True}
            )
        )
        client = GitHubClient()
        entries = await client.get_tree("big", "repo", "main")
        assert len(entries) >= 1  # Returns what we got even if truncated


@pytest.mark.asyncio
class TestFetchFiles:
    async def test_fetch_single_file(self, respx_mock):
        respx_mock.get(
            "https://raw.githubusercontent.com/psf/requests/main/README.md"
        ).mock(
            return_value=__import__("httpx").Response(200, text="# Requests\nHTTP for humans.")
        )
        client = GitHubClient()
        contents = await client.fetch_files("psf", "requests", "main", ["README.md"])
        assert "README.md" in contents
        assert "Requests" in contents["README.md"]

    async def test_fetch_handles_individual_failure(self, respx_mock):
        respx_mock.get(
            "https://raw.githubusercontent.com/psf/requests/main/README.md"
        ).mock(
            return_value=__import__("httpx").Response(200, text="# Requests")
        )
        respx_mock.get(
            "https://raw.githubusercontent.com/psf/requests/main/missing.py"
        ).mock(
            return_value=__import__("httpx").Response(404, text="Not found")
        )
        client = GitHubClient()
        contents = await client.fetch_files(
            "psf", "requests", "main", ["README.md", "missing.py"]
        )
        # Should still have README even though missing.py failed
        assert "README.md" in contents
