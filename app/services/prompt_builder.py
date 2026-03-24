import os

SYSTEM_PROMPT = """You are a senior software engineer analyzing a GitHub repository. \
Your task is to understand what the project does, identify its technology stack, \
and describe its structure.

You MUST respond with a JSON object containing exactly these three fields:
{
  "summary": "A 2-4 sentence human-readable description of what this project does, its purpose, and key features.",
  "technologies": ["List", "of", "main", "languages", "frameworks", "and", "libraries", "used"],
  "structure": "A 1-2 sentence description of how the project is organized (main directories, where source code lives, etc.)"
}

Guidelines:
- For "summary": Be specific about what the project does. Mention the project name.
- For "technologies": Include programming languages, frameworks, key libraries, and tools. Order by importance.
- For "structure": Describe the directory layout concisely. Mention key directories and their purposes.
- Base your analysis only on the provided files and directory structure.
- Respond ONLY with the JSON object, no additional text."""


def build_system_prompt() -> str:
    """Return the system prompt for the LLM."""
    return SYSTEM_PROMPT


def build_user_prompt(
    owner: str,
    repo: str,
    tree_text: str,
    files: list[dict],
) -> str:
    """Build the user prompt with repository context.

    Args:
        owner: Repository owner
        repo: Repository name
        tree_text: Formatted directory tree
        files: List of {path, content} dicts
    """
    sections = [
        f"## Repository: {owner}/{repo}\n",
        "## Directory Structure\n```",
        tree_text,
        "```\n",
    ]

    if files:
        sections.append("## Key Files\n")
        for file_info in files:
            path = file_info["path"]
            content = file_info["content"]
            ext = os.path.splitext(path)[1].lstrip(".")
            sections.append(f"### {path}")
            sections.append(f"```{ext}")
            sections.append(content)
            sections.append("```\n")

    sections.append(
        "## Task\n"
        "Analyze this repository and return a JSON object with the fields: "
        "summary, technologies, structure."
    )

    return "\n".join(sections)
