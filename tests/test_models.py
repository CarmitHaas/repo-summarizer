import pytest
from pydantic import ValidationError

from app.models import SummarizeRequest, SummarizeResponse, ErrorResponse


class TestSummarizeRequest:
    def test_valid_github_url(self):
        req = SummarizeRequest(github_url="https://github.com/psf/requests")
        assert req.github_url == "https://github.com/psf/requests"

    def test_valid_url_with_trailing_slash(self):
        req = SummarizeRequest(github_url="https://github.com/psf/requests/")
        assert "psf/requests" in req.github_url

    def test_valid_url_with_www(self):
        req = SummarizeRequest(github_url="https://www.github.com/psf/requests")
        assert req.github_url.strip()

    def test_invalid_url_random_string(self):
        with pytest.raises(ValidationError):
            SummarizeRequest(github_url="not-a-url")

    def test_invalid_url_missing_repo(self):
        with pytest.raises(ValidationError):
            SummarizeRequest(github_url="https://github.com/psf")

    def test_invalid_url_different_domain(self):
        with pytest.raises(ValidationError):
            SummarizeRequest(github_url="https://gitlab.com/user/repo")

    def test_empty_string(self):
        with pytest.raises(ValidationError):
            SummarizeRequest(github_url="")

    def test_strips_whitespace(self):
        req = SummarizeRequest(github_url="  https://github.com/psf/requests  ")
        assert req.github_url == "https://github.com/psf/requests"

    def test_valid_url_with_query_params(self):
        req = SummarizeRequest(
            github_url="https://github.com/user/repo?tab=readme-ov-file"
        )
        assert "user/repo" in req.github_url

    def test_valid_url_with_fragment(self):
        req = SummarizeRequest(
            github_url="https://github.com/user/repo#section"
        )
        assert "user/repo" in req.github_url


class TestSummarizeResponse:
    def test_valid_response(self):
        resp = SummarizeResponse(
            summary="A Python HTTP library",
            technologies=["Python", "urllib3"],
            structure="Standard package layout",
        )
        assert resp.summary == "A Python HTTP library"
        assert resp.technologies == ["Python", "urllib3"]
        assert resp.structure == "Standard package layout"

    def test_response_requires_all_fields(self):
        with pytest.raises(ValidationError):
            SummarizeResponse(summary="test")

    def test_technologies_must_be_list(self):
        with pytest.raises(ValidationError):
            SummarizeResponse(
                summary="test",
                technologies="Python",  # type: ignore
                structure="test",
            )


class TestErrorResponse:
    def test_default_status(self):
        resp = ErrorResponse(message="Something went wrong")
        assert resp.status == "error"
        assert resp.message == "Something went wrong"

    def test_custom_status(self):
        resp = ErrorResponse(status="error", message="Not found")
        assert resp.status == "error"
