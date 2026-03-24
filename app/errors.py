class InvalidGitHubURLError(ValueError):
    """Raised when the provided URL is not a valid GitHub repository URL."""
    pass


class RepoNotFoundError(Exception):
    """Raised when the GitHub repository does not exist (404)."""
    pass


class RepoAccessDeniedError(Exception):
    """Raised when access to the repository is denied (403)."""
    pass


class EmptyRepoError(Exception):
    """Raised when the repository has no files."""
    pass


class NoAnalyzableFilesError(Exception):
    """Raised when the repository exists but all files are filtered out."""
    pass


class GitHubAPIError(Exception):
    """Raised when a GitHub API call fails unexpectedly."""
    pass


class LLMError(Exception):
    """Raised when the LLM API call fails or returns invalid output."""
    pass


class MissingAPIKeyError(Exception):
    """Raised when the NEBIUS_API_KEY environment variable is not set."""
    pass
