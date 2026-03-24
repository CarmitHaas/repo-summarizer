import logging

from app.services.file_filter import filter_and_prioritize

logger = logging.getLogger(__name__)

# Token budget allocation (out of 120K usable tokens)
TIER_BUDGETS = {
    "tree": 5_000,
    1: 15_000,
    2: 20_000,
    3: 50_000,
    4: 30_000,
}

DEFAULT_BUDGET = 120_000  # 128K context - 4K overhead - 4K safety


class ContextManager:
    def estimate_tokens(self, text: str) -> int:
        """Estimate token count using character-based approximation (~4 chars/token)."""
        return len(text) // 4

    def build_tree_text(self, entries: list[dict], max_tokens: int = 5000) -> str:
        """Build an indented directory tree from tree entries.

        Truncates at max depth if tree exceeds token budget.
        """
        # Build tree structure
        dirs: dict[str, list[str]] = {}
        files_at_root: list[str] = []

        for entry in entries:
            path = entry.get("path", "")
            if "/" in path:
                parts = path.split("/")
                dir_path = "/".join(parts[:-1])
                if dir_path not in dirs:
                    dirs[dir_path] = []
                dirs[dir_path].append(parts[-1])
            else:
                files_at_root.append(path)

        # Format as indented text
        lines = []
        for f in sorted(files_at_root):
            lines.append(f)

        rendered_dirs: set[str] = set()
        for dir_path in sorted(dirs.keys()):
            depth = dir_path.count("/")
            indent = "  " * depth

            # Ensure parent directories are rendered
            parts = dir_path.split("/")
            for i in range(len(parts)):
                ancestor = "/".join(parts[: i + 1])
                if ancestor not in rendered_dirs:
                    ancestor_indent = "  " * i
                    lines.append(f"{ancestor_indent}{parts[i]}/")
                    rendered_dirs.add(ancestor)

            # Add files in this directory
            file_indent = "  " * (depth + 1)
            for f in sorted(dirs[dir_path])[:20]:  # Cap files per dir at 20
                lines.append(f"{file_indent}{f}")
            if len(dirs[dir_path]) > 20:
                lines.append(f"{file_indent}... and {len(dirs[dir_path]) - 20} more files")

        tree_text = "\n".join(lines)

        # Check budget and truncate if needed
        if self.estimate_tokens(tree_text) > max_tokens:
            # Rebuild with depth limit
            max_depth = 3
            lines = []
            seen_dirs: set[str] = set()
            truncated_count = 0

            for f in sorted(files_at_root):
                lines.append(f)

            trunc_rendered: set[str] = set()
            for dir_path in sorted(dirs.keys()):
                depth = dir_path.count("/")
                if depth >= max_depth:
                    truncated_count += len(dirs[dir_path])
                    continue

                # Render parent directories
                parts = dir_path.split("/")
                for i in range(len(parts)):
                    ancestor = "/".join(parts[: i + 1])
                    if ancestor not in trunc_rendered:
                        lines.append(f"{'  ' * i}{parts[i]}/")
                        trunc_rendered.add(ancestor)

                file_indent = "  " * (depth + 1)
                for f in sorted(dirs[dir_path])[:10]:
                    lines.append(f"{file_indent}{f}")
                if len(dirs[dir_path]) > 10:
                    lines.append(f"{indent}... and {len(dirs[dir_path]) - 10} more files")

            if truncated_count:
                lines.append(f"\n... and {truncated_count} more files in deeper directories")

            tree_text = "\n".join(lines)

        return tree_text

    def truncate_content(self, content: str, max_tokens: int) -> str:
        """Truncate content to fit within a token budget."""
        if self.estimate_tokens(content) <= max_tokens:
            return content

        # Truncate by characters (max_tokens * 4 chars)
        max_chars = max_tokens * 4
        truncated = content[:max_chars]

        # Try to truncate at a line boundary
        last_newline = truncated.rfind("\n")
        if last_newline > max_chars * 0.8:  # Don't lose too much
            truncated = truncated[:last_newline]

        remaining_lines = content[len(truncated):].count("\n")
        truncated += f"\n\n[...truncated, {remaining_lines} more lines]"
        return truncated

    def assemble_context(
        self,
        tree_entries: list[dict],
        file_contents: dict[str, str],
        budget: int = DEFAULT_BUDGET,
    ) -> dict:
        """Assemble repository context within a token budget.

        Returns dict with:
            tree_text: formatted directory tree
            files: list of {path, content} dicts
            stats: {files_included, files_skipped, tokens_used}
        """
        tiers = filter_and_prioritize(tree_entries)
        tokens_used = 0
        files_included = []
        files_skipped = 0

        # Build tree text
        tree_budget = min(TIER_BUDGETS["tree"], budget // 10)
        tree_text = self.build_tree_text(tree_entries, max_tokens=tree_budget)
        tokens_used += self.estimate_tokens(tree_text)

        # Process each tier
        for tier_num in (1, 2, 3, 4):
            tier_budget = TIER_BUDGETS.get(tier_num, 0)
            tier_remaining = tier_budget

            for entry in tiers.get(tier_num, []):
                path = entry["path"]
                content = file_contents.get(path)
                if content is None:
                    continue

                content_tokens = self.estimate_tokens(content)

                if content_tokens > tier_remaining:
                    if tier_remaining > 200:  # Worth truncating
                        content = self.truncate_content(content, tier_remaining)
                        content_tokens = self.estimate_tokens(content)
                    else:
                        files_skipped += 1
                        continue

                if tokens_used + content_tokens > budget:
                    files_skipped += 1
                    continue

                files_included.append({"path": path, "content": content})
                tokens_used += content_tokens
                tier_remaining -= content_tokens

        # Count files we didn't fetch content for
        total_filtered = sum(len(v) for v in tiers.values())
        files_with_content = len(file_contents)
        unfetched = total_filtered - files_with_content

        return {
            "tree_text": tree_text,
            "files": files_included,
            "stats": {
                "files_included": len(files_included),
                "files_skipped": files_skipped + unfetched,
                "tokens_used": tokens_used,
            },
        }
