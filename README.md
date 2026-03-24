# GitHub Repository Summarizer API

A FastAPI service that takes a GitHub repository URL and returns an LLM-generated summary: what the project does, what technologies it uses, and how it's structured.

## Setup & Run

### Prerequisites

- Python 3.10+
- At least one LLM API key (Nebius, Claude, or Gemini - auto-detected)

### Installation

```bash
git clone https://github.com/CarmitHaas/repo-summarizer.git
cd repo-summarizer

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

### Configuration

Copy the example env file and add your API key(s):

```bash
cp .env.example .env
```

The service auto-detects available providers in this order: Nebius > Claude > Gemini. You only need one.

Optionally, set a GitHub token for higher rate limits (5,000 req/hr instead of 60):

```bash
export GITHUB_TOKEN="your-github-token"
```

### Start the server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Test it

```bash
curl -X POST http://localhost:8000/summarize \
  -H "Content-Type: application/json" \
  -d '{"github_url": "https://github.com/psf/requests"}'
```

**Note:** Large repositories may take 30-90 seconds to process due to LLM inference time.

## How It Works

### The Problem

Repositories can contain thousands of files, but LLMs have limited context windows. We need to select the most informative files while staying within token limits.

### Strategy: Tiered Priority System

Files are classified into 4 tiers of importance:

| Tier | Budget | What's Included | Why |
|------|--------|-----------------|-----|
| 1 | 15K tokens | README files | Best single source of "what does this project do" |
| 2 | 20K tokens | Config/manifest files (package.json, pyproject.toml, Dockerfile, CI configs, etc.) | Reveal the technology stack and build process |
| 3 | 50K tokens | Entry point files (main.py, index.js, app.py, etc.) | Show how the project is structured and what it actually does |
| 4 | 30K tokens | Other source files, sorted shallow-first | Fill in remaining understanding |

The full directory tree (budget: 5K tokens) is always included for structural context.

### What Gets Skipped

- **Directories:** node_modules/, .git/, vendor/, dist/, build/, __pycache__/, .venv/
- **Binary files:** images, fonts, archives, compiled files
- **Generated files:** lock files, minified files, source maps
- **Oversized files:** anything > 500KB

### Multi-Provider LLM Support

The service supports multiple LLM providers with automatic fallback:

| Provider | Model | Context Window |
|----------|-------|---------------|
| Nebius | Meta-Llama-3.1-70B-Instruct | 128K |
| Anthropic | Claude Sonnet | 200K |
| Google | Gemini 2.0 Flash | 1M |

## Running Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

---

Carmit Haas | DevOps Engineer & Lead Instructor
