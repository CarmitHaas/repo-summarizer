from pydantic import BaseModel, field_validator
import re


class SummarizeRequest(BaseModel):
    github_url: str

    @field_validator("github_url")
    @classmethod
    def validate_github_url(cls, v: str) -> str:
        pattern = r"(?:https?://)?(?:www\.)?github\.com/[^/\s?#]+/[^/\s.?#]+"
        if not re.match(pattern, v.strip()):
            raise ValueError(
                "Invalid GitHub URL format. Expected: https://github.com/{owner}/{repo}"
            )
        return v.strip()


class SummarizeResponse(BaseModel):
    summary: str
    technologies: list[str]
    structure: str


class ErrorResponse(BaseModel):
    status: str = "error"
    message: str
