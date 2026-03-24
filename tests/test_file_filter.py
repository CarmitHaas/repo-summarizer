import pytest

from app.services.file_filter import should_skip, classify_tier, filter_and_prioritize


class TestShouldSkip:
    def test_skip_node_modules(self):
        assert should_skip("node_modules/express/index.js") is True

    def test_skip_git_directory(self):
        assert should_skip(".git/config") is True

    def test_skip_pycache(self):
        assert should_skip("__pycache__/main.cpython-310.pyc") is True

    def test_skip_dist(self):
        assert should_skip("dist/bundle.min.js") is True

    def test_skip_venv(self):
        assert should_skip(".venv/lib/python3.10/site.py") is True
        assert should_skip("venv/bin/activate") is True

    def test_skip_binary_extensions(self):
        assert should_skip("assets/logo.png") is True
        assert should_skip("image.jpg") is True
        assert should_skip("font.woff2") is True
        assert should_skip("archive.zip") is True
        assert should_skip("lib.so") is True

    def test_skip_lock_files(self):
        assert should_skip("package-lock.json") is True
        assert should_skip("yarn.lock") is True
        assert should_skip("Pipfile.lock") is True
        assert should_skip("poetry.lock") is True
        assert should_skip("Cargo.lock") is True
        assert should_skip("go.sum") is True

    def test_skip_minified_files(self):
        assert should_skip("app.min.js") is True
        assert should_skip("style.min.css") is True

    def test_skip_sourcemaps(self):
        assert should_skip("app.js.map") is True

    def test_skip_ds_store(self):
        assert should_skip(".DS_Store") is True

    def test_do_not_skip_readme(self):
        assert should_skip("README.md") is False

    def test_do_not_skip_source_files(self):
        assert should_skip("src/main.py") is False
        assert should_skip("lib/utils.ts") is False
        assert should_skip("cmd/server/main.go") is False

    def test_do_not_skip_config_files(self):
        assert should_skip("package.json") is False
        assert should_skip("pyproject.toml") is False
        assert should_skip("Dockerfile") is False

    def test_skip_build_directory(self):
        assert should_skip("build/output.js") is True

    def test_skip_coverage(self):
        assert should_skip("coverage/lcov.info") is True

    def test_skip_target_directory(self):
        assert should_skip("target/debug/main") is True


class TestClassifyTier:
    def test_tier_1_readme(self):
        assert classify_tier("README.md") == 1
        assert classify_tier("README.rst") == 1
        assert classify_tier("README.txt") == 1
        assert classify_tier("README") == 1

    def test_tier_2_package_json(self):
        assert classify_tier("package.json") == 2

    def test_tier_2_pyproject_toml(self):
        assert classify_tier("pyproject.toml") == 2

    def test_tier_2_dockerfile(self):
        assert classify_tier("Dockerfile") == 2

    def test_tier_2_makefile(self):
        assert classify_tier("Makefile") == 2

    def test_tier_2_requirements_txt(self):
        assert classify_tier("requirements.txt") == 2

    def test_tier_2_github_workflows(self):
        assert classify_tier(".github/workflows/ci.yml") == 2

    def test_tier_2_docker_compose(self):
        assert classify_tier("docker-compose.yml") == 2
        assert classify_tier("docker-compose.yaml") == 2

    def test_tier_3_entry_points(self):
        assert classify_tier("main.py") == 3
        assert classify_tier("app.py") == 3
        assert classify_tier("index.js") == 3
        assert classify_tier("index.ts") == 3

    def test_tier_3_src_init(self):
        assert classify_tier("src/mypackage/__init__.py") == 3

    def test_tier_4_regular_source(self):
        assert classify_tier("src/utils.py") == 4
        assert classify_tier("lib/helpers.js") == 4
        assert classify_tier("internal/config.go") == 4


class TestFilterAndPrioritize:
    def test_filters_skip_files(self, tree_with_skippable_files):
        tiers = filter_and_prioritize(tree_with_skippable_files)
        all_paths = []
        for tier_files in tiers.values():
            all_paths.extend(f["path"] for f in tier_files)

        assert "node_modules/express/index.js" not in all_paths
        assert "package-lock.json" not in all_paths
        assert "dist/bundle.min.js" not in all_paths
        assert "assets/logo.png" not in all_paths
        assert ".git/config" not in all_paths
        assert "__pycache__/main.cpython-310.pyc" not in all_paths

    def test_includes_important_files(self, tree_with_skippable_files):
        tiers = filter_and_prioritize(tree_with_skippable_files)
        tier1_paths = [f["path"] for f in tiers.get(1, [])]
        tier2_paths = [f["path"] for f in tiers.get(2, [])]

        assert "README.md" in tier1_paths
        assert "package.json" in tier2_paths
        assert "Dockerfile" in tier2_paths

    def test_only_processes_blobs(self, small_tree_entries):
        tiers = filter_and_prioritize(small_tree_entries)
        all_entries = []
        for tier_files in tiers.values():
            all_entries.extend(tier_files)

        for entry in all_entries:
            assert entry["type"] == "blob"

    def test_skips_large_files(self):
        entries = [
            {"path": "huge_file.py", "type": "blob", "size": 600000, "sha": "x"},  # > 500KB
            {"path": "normal.py", "type": "blob", "size": 1000, "sha": "y"},
        ]
        tiers = filter_and_prioritize(entries)
        all_paths = []
        for tier_files in tiers.values():
            all_paths.extend(f["path"] for f in tier_files)

        assert "huge_file.py" not in all_paths
        assert "normal.py" in all_paths

    def test_tier_4_sorted_by_depth(self, small_tree_entries):
        tiers = filter_and_prioritize(small_tree_entries)
        tier4 = tiers.get(4, [])
        if len(tier4) > 1:
            depths = [f["path"].count("/") for f in tier4]
            assert depths == sorted(depths), "Tier 4 files should be sorted by depth (shallow first)"
