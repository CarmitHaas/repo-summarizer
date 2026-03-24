import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create a test client with mocked API key check."""
    with patch.dict("os.environ", {"NEBIUS_API_KEY": "test-key"}):
        from app.main import app
        return TestClient(app)


class TestHealthEndpoint:
    def test_health_check(self, client):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"


class TestSummarizeEndpoint:
    def test_endpoint_exists(self, client):
        """Blocking criteria: POST /summarize endpoint exists."""
        response = client.post(
            "/summarize",
            json={"github_url": "https://github.com/psf/requests"},
        )
        # Should not be 404 (endpoint not found) or 405 (method not allowed)
        assert response.status_code != 404
        assert response.status_code != 405

    def test_accepts_correct_format(self, client):
        """Blocking criteria: Accepts the specified request format."""
        mock_result = {
            "summary": "A Python HTTP library",
            "technologies": ["Python"],
            "structure": "Standard layout",
        }
        with patch("app.main.summarize_repo", new_callable=AsyncMock, return_value=mock_result):
            response = client.post(
                "/summarize",
                json={"github_url": "https://github.com/psf/requests"},
            )
            assert response.status_code == 200

    def test_returns_correct_response_format(self, client):
        """Blocking criteria: Response matches specified format."""
        mock_result = {
            "summary": "A Python HTTP library for humans.",
            "technologies": ["Python", "urllib3", "certifi"],
            "structure": "Standard Python package layout.",
        }
        with patch("app.main.summarize_repo", new_callable=AsyncMock, return_value=mock_result):
            response = client.post(
                "/summarize",
                json={"github_url": "https://github.com/psf/requests"},
            )
            data = response.json()
            assert "summary" in data
            assert "technologies" in data
            assert "structure" in data
            assert isinstance(data["summary"], str)
            assert isinstance(data["technologies"], list)
            assert isinstance(data["structure"], str)

    def test_invalid_url_returns_422(self, client):
        response = client.post(
            "/summarize",
            json={"github_url": "not-a-valid-url"},
        )
        assert response.status_code == 422

    def test_missing_field_returns_422(self, client):
        response = client.post(
            "/summarize",
            json={},
        )
        assert response.status_code == 422

    def test_empty_body_returns_422(self, client):
        response = client.post(
            "/summarize",
            content=b"",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422


class TestErrorHandling:
    def test_repo_not_found_returns_404(self, client):
        from app.errors import RepoNotFoundError

        with patch(
            "app.main.summarize_repo",
            new_callable=AsyncMock,
            side_effect=RepoNotFoundError("Repository not found: fake/repo"),
        ):
            response = client.post(
                "/summarize",
                json={"github_url": "https://github.com/fake/nonexistent"},
            )
            assert response.status_code == 404
            data = response.json()
            assert data["status"] == "error"
            assert "message" in data

    def test_repo_access_denied_returns_403(self, client):
        from app.errors import RepoAccessDeniedError

        with patch(
            "app.main.summarize_repo",
            new_callable=AsyncMock,
            side_effect=RepoAccessDeniedError("Access denied"),
        ):
            response = client.post(
                "/summarize",
                json={"github_url": "https://github.com/private/repo"},
            )
            assert response.status_code == 403

    def test_llm_error_returns_502(self, client):
        from app.errors import LLMError

        with patch(
            "app.main.summarize_repo",
            new_callable=AsyncMock,
            side_effect=LLMError("LLM service error"),
        ):
            response = client.post(
                "/summarize",
                json={"github_url": "https://github.com/psf/requests"},
            )
            assert response.status_code == 502

    def test_github_api_error_returns_502(self, client):
        from app.errors import GitHubAPIError

        with patch(
            "app.main.summarize_repo",
            new_callable=AsyncMock,
            side_effect=GitHubAPIError("GitHub API timeout"),
        ):
            response = client.post(
                "/summarize",
                json={"github_url": "https://github.com/psf/requests"},
            )
            assert response.status_code == 502

    def test_missing_api_key_returns_503(self, client):
        from app.errors import MissingAPIKeyError

        with patch(
            "app.main.summarize_repo",
            new_callable=AsyncMock,
            side_effect=MissingAPIKeyError("NEBIUS_API_KEY not set"),
        ):
            response = client.post(
                "/summarize",
                json={"github_url": "https://github.com/psf/requests"},
            )
            assert response.status_code == 503
