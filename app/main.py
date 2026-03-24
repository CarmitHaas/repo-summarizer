import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

load_dotenv()

from app.errors import (
    EmptyRepoError,
    GitHubAPIError,
    InvalidGitHubURLError,
    LLMError,
    MissingAPIKeyError,
    NoAnalyzableFilesError,
    RepoAccessDeniedError,
    RepoNotFoundError,
)
from app.models import ErrorResponse, SummarizeRequest, SummarizeResponse
from app.services.summarizer import summarize_repo

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    has_key = any(
        os.environ.get(k)
        for k in ("NEBIUS_API_KEY", "CLAUDE_API_KEY", "GEMINI_API_KEY")
    )
    if not has_key:
        logger.warning(
            "No LLM API key found. Set one of: "
            "NEBIUS_API_KEY, CLAUDE_API_KEY, or GEMINI_API_KEY. "
            "Requests to /summarize will fail."
        )
    yield


app = FastAPI(
    title="GitHub Repository Summarizer",
    description="Summarize GitHub repositories using LLM analysis",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
async def health_check():
    return {"status": "ok"}


@app.post("/summarize", response_model=SummarizeResponse)
async def summarize_endpoint(request: SummarizeRequest):
    result = await summarize_repo(request.github_url)
    return SummarizeResponse(**result)


# --- Exception Handlers ---


def _error_response(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(message=message).model_dump(),
    )


@app.exception_handler(InvalidGitHubURLError)
async def invalid_url_handler(request: Request, exc: InvalidGitHubURLError):
    return _error_response(422, str(exc))


@app.exception_handler(RepoNotFoundError)
async def repo_not_found_handler(request: Request, exc: RepoNotFoundError):
    return _error_response(404, str(exc))


@app.exception_handler(RepoAccessDeniedError)
async def repo_access_denied_handler(request: Request, exc: RepoAccessDeniedError):
    return _error_response(403, str(exc))


@app.exception_handler(EmptyRepoError)
async def empty_repo_handler(request: Request, exc: EmptyRepoError):
    return _error_response(422, str(exc))


@app.exception_handler(NoAnalyzableFilesError)
async def no_analyzable_files_handler(request: Request, exc: NoAnalyzableFilesError):
    return _error_response(422, str(exc))


@app.exception_handler(GitHubAPIError)
async def github_api_error_handler(request: Request, exc: GitHubAPIError):
    return _error_response(502, str(exc))


@app.exception_handler(LLMError)
async def llm_error_handler(request: Request, exc: LLMError):
    return _error_response(502, str(exc))


@app.exception_handler(MissingAPIKeyError)
async def missing_api_key_handler(request: Request, exc: MissingAPIKeyError):
    return _error_response(503, str(exc))


@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return _error_response(500, "An unexpected error occurred")
