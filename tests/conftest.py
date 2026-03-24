import pytest


@pytest.fixture
def small_tree_entries():
    """A small repo tree (like a simple Python package)."""
    return [
        {"path": "README.md", "type": "blob", "size": 2048, "sha": "abc1"},
        {"path": "setup.py", "type": "blob", "size": 512, "sha": "abc2"},
        {"path": "requirements.txt", "type": "blob", "size": 128, "sha": "abc3"},
        {"path": "src", "type": "tree", "sha": "abc4"},
        {"path": "src/__init__.py", "type": "blob", "size": 0, "sha": "abc5"},
        {"path": "src/main.py", "type": "blob", "size": 4096, "sha": "abc6"},
        {"path": "src/utils.py", "type": "blob", "size": 2048, "sha": "abc7"},
        {"path": "tests", "type": "tree", "sha": "abc8"},
        {"path": "tests/test_main.py", "type": "blob", "size": 1024, "sha": "abc9"},
        {"path": "LICENSE", "type": "blob", "size": 1084, "sha": "abc10"},
    ]


@pytest.fixture
def tree_with_skippable_files():
    """A repo tree with files that should be skipped."""
    return [
        {"path": "README.md", "type": "blob", "size": 1024, "sha": "a1"},
        {"path": "package.json", "type": "blob", "size": 512, "sha": "a2"},
        {"path": "package-lock.json", "type": "blob", "size": 500000, "sha": "a3"},
        {"path": "node_modules/express/index.js", "type": "blob", "size": 1024, "sha": "a4"},
        {"path": "node_modules/lodash/lodash.js", "type": "blob", "size": 200000, "sha": "a5"},
        {"path": "src/index.js", "type": "blob", "size": 2048, "sha": "a6"},
        {"path": "src/app.js", "type": "blob", "size": 4096, "sha": "a7"},
        {"path": "dist/bundle.min.js", "type": "blob", "size": 100000, "sha": "a8"},
        {"path": "assets/logo.png", "type": "blob", "size": 50000, "sha": "a9"},
        {"path": ".git/config", "type": "blob", "size": 256, "sha": "a10"},
        {"path": "__pycache__/main.cpython-310.pyc", "type": "blob", "size": 4096, "sha": "a11"},
        {"path": "Dockerfile", "type": "blob", "size": 256, "sha": "a12"},
        {"path": ".github/workflows/ci.yml", "type": "blob", "size": 512, "sha": "a13"},
    ]


@pytest.fixture
def large_tree_entries():
    """A large repo tree (1000+ files) for context management testing."""
    entries = [
        {"path": "README.md", "type": "blob", "size": 5000, "sha": "l1"},
        {"path": "pyproject.toml", "type": "blob", "size": 800, "sha": "l2"},
        {"path": "Dockerfile", "type": "blob", "size": 300, "sha": "l3"},
    ]
    # Add 500 source files across nested directories
    for i in range(500):
        depth = i % 5
        path_parts = [f"dir{j}" for j in range(depth + 1)]
        path_parts.append(f"file_{i}.py")
        entries.append({
            "path": "/".join(path_parts),
            "size": 2000 + (i * 100),
            "type": "blob",
            "sha": f"l{i+4}",
        })
    return entries


@pytest.fixture
def mock_llm_response():
    """A valid LLM response matching the expected format."""
    return {
        "summary": "This is a Python library for making HTTP requests simply and elegantly.",
        "technologies": ["Python", "urllib3", "certifi"],
        "structure": "Standard Python package layout with source in src/requests/, tests in tests/.",
    }


@pytest.fixture
def mock_repo_info():
    """Mock GitHub repo info response."""
    return {
        "name": "requests",
        "full_name": "psf/requests",
        "default_branch": "main",
        "description": "A simple, yet elegant, HTTP library.",
        "private": False,
    }
