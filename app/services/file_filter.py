import os
from fnmatch import fnmatch

SKIP_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", "__pycache__",
    ".next", ".venv", "venv", ".tox", ".mypy_cache", ".pytest_cache",
    "coverage", ".nyc_output", "target", "bin", "obj", ".gradle",
    ".idea", ".vscode", "env", ".eggs", ".cache",
}

SKIP_EXTENSIONS = {
    ".lock", ".min.js", ".min.css", ".map", ".pyc", ".pyo",
    ".class", ".o", ".so", ".dylib", ".dll", ".exe",
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".bmp", ".webp",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".pdf", ".zip", ".tar", ".gz", ".rar", ".7z", ".bz2", ".xz",
    ".mp3", ".mp4", ".avi", ".mov", ".wav", ".flac", ".ogg",
    ".wasm", ".pb", ".bin", ".dat", ".db", ".sqlite",
}

SKIP_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "Pipfile.lock", "poetry.lock", "composer.lock",
    "Gemfile.lock", "Cargo.lock", "go.sum",
    ".DS_Store", "Thumbs.db", ".gitattributes",
}

TIER_1_FILES = {"README.md", "README.rst", "README.txt", "README"}

TIER_2_FILES = {
    "package.json", "pyproject.toml", "setup.py", "setup.cfg",
    "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "build.gradle.kts",
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
    "Makefile", "CMakeLists.txt", "Taskfile.yml",
    "requirements.txt", "Gemfile", "composer.json",
    "tsconfig.json", "webpack.config.js", "vite.config.ts", "vite.config.js",
    ".env.example", "nx.json", "turbo.json",
}

TIER_2_PATTERNS = [
    ".github/workflows/*.yml",
    ".github/workflows/*.yaml",
]

TIER_3_PATTERNS = [
    "main.*", "app.*", "index.*", "lib.*", "mod.*",
    "server.*", "cli.*", "run.*",
    "src/*/__init__.py", "src/*/main.*",
    "cmd/*/main.go", "cmd/main.go",
]

MAX_FILE_SIZE = 500_000  # 500KB — skip files larger than this


def should_skip(path: str) -> bool:
    """Check if a file path should be skipped based on directory, extension, or filename."""
    parts = path.split("/")
    filename = parts[-1]

    # Check skip directories
    for part in parts[:-1]:  # Check all directory components
        if part in SKIP_DIRS:
            return True

    # Check skip files by exact name
    if filename in SKIP_FILES:
        return True

    # Check skip extensions
    _, ext = os.path.splitext(filename)
    if ext.lower() in SKIP_EXTENSIONS:
        return True

    # Check compound extensions like .min.js, .min.css
    if ".min." in filename:
        return True

    return False


def classify_tier(path: str) -> int:
    """Classify a file path into tier 1-4 based on importance."""
    filename = os.path.basename(path)

    # Tier 1: README files
    if filename in TIER_1_FILES:
        return 1

    # Tier 2: Config/manifest files (exact match)
    if filename in TIER_2_FILES:
        return 2

    # Tier 2: Config files (glob patterns)
    for pattern in TIER_2_PATTERNS:
        if fnmatch(path, pattern):
            return 2

    # Tier 3: Entry points and core source (glob patterns)
    for pattern in TIER_3_PATTERNS:
        if fnmatch(path, pattern) or fnmatch(filename, pattern):
            return 3

    # Tier 4: Everything else
    return 4


def filter_and_prioritize(tree_entries: list[dict]) -> dict[int, list[dict]]:
    """Filter tree entries and classify into prioritized tiers.

    Returns dict mapping tier number (1-4) to list of entries, sorted by priority.
    Only processes blob (file) entries. Skips files matching skip rules or exceeding size limit.
    """
    tiers: dict[int, list[dict]] = {1: [], 2: [], 3: [], 4: []}

    for entry in tree_entries:
        # Only process files (blobs), not directories (trees)
        if entry.get("type") != "blob":
            continue

        path = entry.get("path", "")

        # Skip by rules
        if should_skip(path):
            continue

        # Skip oversized files
        if entry.get("size", 0) > MAX_FILE_SIZE:
            continue

        tier = classify_tier(path)
        tiers[tier].append(entry)

    # Sort tier 3 and 4 by depth (shallow first), then alphabetically
    for tier_num in (3, 4):
        tiers[tier_num].sort(key=lambda e: (e["path"].count("/"), e["path"]))

    return tiers
