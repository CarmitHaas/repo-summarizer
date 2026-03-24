import logging

from app.errors import EmptyRepoError, NoAnalyzableFilesError
from app.services.context_manager import ContextManager
from app.services.file_filter import filter_and_prioritize
from app.services.github_client import GitHubClient
from app.services.llm_client import LLMClient
from app.services.prompt_builder import build_system_prompt, build_user_prompt

logger = logging.getLogger(__name__)


async def summarize_repo(github_url: str) -> dict:
    """Orchestrate the full summarization pipeline.

    1. Parse URL → extract owner/repo
    2. Fetch repo info → validate existence, get default branch
    3. Fetch tree → get full recursive tree
    4. Filter & prioritize → apply skip list, classify tiers
    5. Fetch file contents → concurrent fetch of priority files
    6. Assemble context → build within token budget
    7. Build prompts → system + user prompt
    8. Call LLM → get structured summary
    9. Return parsed response
    """
    github_client = None
    llm_client = None

    try:
        github_client = GitHubClient()
        llm_client = LLMClient()
        # Step 1: Parse URL
        owner, repo = github_client.parse_github_url(github_url)
        logger.info(f"Summarizing repository: {owner}/{repo}")

        # Step 2: Validate repo exists and get default branch
        repo_info = await github_client.get_repo_info(owner, repo)
        default_branch = repo_info.get("default_branch", "main")

        # Step 3: Fetch tree
        tree_entries = await github_client.get_tree(owner, repo, default_branch)
        if not tree_entries:
            raise EmptyRepoError(f"Repository {owner}/{repo} appears to be empty")

        # Step 4: Filter and prioritize
        tiers = filter_and_prioritize(tree_entries)
        total_files = sum(len(v) for v in tiers.values())
        if total_files == 0:
            raise NoAnalyzableFilesError(
                f"Repository {owner}/{repo} has no analyzable source files "
                "(all files were filtered out)"
            )

        # Step 5: Determine which files to fetch (priority order, limited count)
        paths_to_fetch = []
        max_files = 50  # Cap total files to fetch
        for tier_num in (1, 2, 3, 4):
            for entry in tiers.get(tier_num, []):
                if len(paths_to_fetch) >= max_files:
                    break
                paths_to_fetch.append(entry["path"])

        logger.info(
            f"Fetching {len(paths_to_fetch)} files from {total_files} filtered entries"
        )

        # Step 6: Fetch file contents
        file_contents = await github_client.fetch_files(
            owner, repo, default_branch, paths_to_fetch
        )

        # Step 7: Assemble context within token budget
        context_manager = ContextManager()
        context = context_manager.assemble_context(tree_entries, file_contents)

        logger.info(
            f"Context assembled: {context['stats']['files_included']} files, "
            f"~{context['stats']['tokens_used']} tokens"
        )

        # Step 8: Build prompts
        system_prompt = build_system_prompt()
        user_prompt = build_user_prompt(
            owner, repo, context["tree_text"], context["files"]
        )

        # Step 9: Call LLM
        result = await llm_client.summarize(system_prompt, user_prompt)
        return result

    finally:
        if github_client:
            await github_client.close()
        if llm_client:
            await llm_client.close()
