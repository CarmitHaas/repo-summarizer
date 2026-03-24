import pytest

from app.services.context_manager import ContextManager


class TestEstimateTokens:
    def setup_method(self):
        self.cm = ContextManager()

    def test_empty_string(self):
        assert self.cm.estimate_tokens("") == 0

    def test_short_text(self):
        tokens = self.cm.estimate_tokens("Hello world")
        assert tokens > 0
        assert tokens == len("Hello world") // 4

    def test_code_block(self):
        code = "def main():\n    print('hello')\n    return 0\n"
        tokens = self.cm.estimate_tokens(code)
        assert tokens == len(code) // 4


class TestBuildTreeText:
    def setup_method(self):
        self.cm = ContextManager()

    def test_simple_tree(self, small_tree_entries):
        tree_text = self.cm.build_tree_text(small_tree_entries)
        assert "README.md" in tree_text
        assert "src/" in tree_text or "src" in tree_text
        assert "main.py" in tree_text

    def test_tree_truncation_on_large_input(self, large_tree_entries):
        tree_text = self.cm.build_tree_text(large_tree_entries, max_tokens=500)
        tokens = self.cm.estimate_tokens(tree_text)
        # Should be within budget (allow some slack for truncation message)
        assert tokens <= 600  # small buffer for truncation note


class TestTruncateContent:
    def setup_method(self):
        self.cm = ContextManager()

    def test_short_content_not_truncated(self):
        content = "short content"
        result = self.cm.truncate_content(content, max_tokens=100)
        assert result == content

    def test_long_content_truncated(self):
        content = "x" * 10000  # ~2500 tokens at 4 chars/token
        result = self.cm.truncate_content(content, max_tokens=500)
        assert len(result) < len(content)
        assert "truncated" in result.lower()

    def test_truncated_content_within_budget(self):
        content = "line\n" * 5000
        result = self.cm.truncate_content(content, max_tokens=1000)
        tokens = self.cm.estimate_tokens(result)
        # Allow some slack for the truncation message itself
        assert tokens <= 1100


class TestAssembleContext:
    def setup_method(self):
        self.cm = ContextManager()

    def test_assembles_with_small_repo(self, small_tree_entries):
        file_contents = {
            "README.md": "# My Project\nA simple project.",
            "setup.py": "from setuptools import setup\nsetup(name='myproject')",
            "src/main.py": "def main():\n    print('hello')\n\nif __name__ == '__main__':\n    main()",
        }
        result = self.cm.assemble_context(small_tree_entries, file_contents)

        assert "tree_text" in result
        assert "files" in result
        assert "stats" in result
        assert result["stats"]["files_included"] > 0

    def test_stays_within_budget(self, large_tree_entries):
        # Create file contents that would exceed budget if all included
        file_contents = {}
        for entry in large_tree_entries:
            if entry["type"] == "blob":
                file_contents[entry["path"]] = "x" * 5000  # each file ~1250 tokens

        result = self.cm.assemble_context(large_tree_entries, file_contents, budget=50000)
        assert result["stats"]["tokens_used"] <= 55000  # Allow small slack

    def test_prioritizes_tiers(self, small_tree_entries):
        file_contents = {
            "README.md": "# Important README content",
            "setup.py": "setup config",
            "src/main.py": "main source code",
            "src/utils.py": "utility functions",
            "tests/test_main.py": "test code",
        }
        result = self.cm.assemble_context(small_tree_entries, file_contents)
        included_paths = [f["path"] for f in result["files"]]

        # README (tier 1) should always be included
        assert "README.md" in included_paths

    def test_returns_stats(self, small_tree_entries):
        file_contents = {"README.md": "content"}
        result = self.cm.assemble_context(small_tree_entries, file_contents)

        assert "files_included" in result["stats"]
        assert "files_skipped" in result["stats"]
        assert "tokens_used" in result["stats"]
        assert isinstance(result["stats"]["tokens_used"], int)
