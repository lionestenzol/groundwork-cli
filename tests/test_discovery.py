"""Two detection bugs, pinned by tests.

1. A repo that is flat *and* has code subdirs lost every root-level file —
   `discover_systems` returned only the subdirs. On a repo whose engine lives
   at the root that is most of the codebase.
2. `compute_insights` matched only Python and *.ts test names, so a subsystem
   tested with `node --test` (*.test.mjs) was reported as having no tests.

Both are proved here against real trees on disk, not mocks.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from groundwork import build_map, indexer


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _flat_repo(root: Path) -> None:
    """Root-level engine + two subdirectory subsystems — the shape that broke."""
    (root / "engine.js").write_text("export class Engine {}\n" * 40, encoding="utf-8")
    (root / "adapter.js").write_text("import './engine.js';\n" * 10, encoding="utf-8")
    (root / "engine-test.js").write_text("// root test suite\n", encoding="utf-8")
    (root / "pkg").mkdir()
    (root / "pkg" / "index.mjs").write_text("export const a = 1;\n", encoding="utf-8")
    (root / "pkg" / "a.test.mjs").write_text("import 'node:assert';\n", encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "notes.md").write_text("no source here\n", encoding="utf-8")


def _entry(index: dict, path: str) -> dict:
    return next(e for e in index["entries"] if e["path"] == path)


def test_root_files_are_indexed_alongside_subdir_subsystems(tmp_path: Path) -> None:
    repo = tmp_path / "flat"
    repo.mkdir()
    _flat_repo(repo)

    index = indexer.build_index(repo, out_dir=".gw")
    paths = {e["path"] for e in index["entries"]}

    assert "." in paths, "root-level source files must become a subsystem"
    assert "pkg" in paths
    assert "docs" not in paths, "a dir with no source is still not a subsystem"

    root_entry = _entry(index, ".")
    assert root_entry["shallow"] is True
    # engine.js + adapter.js + engine-test.js, and nothing from pkg/.
    assert root_entry["file_count"] == 3, root_entry
    assert _entry(index, "pkg")["file_count"] == 2

    # No double counting: the root subsystem must not re-measure pkg/.
    assert root_entry["total_loc"] == 51, root_entry


def test_single_package_fallback_still_covers_the_whole_tree(tmp_path: Path) -> None:
    """A repo with no code subdirs keeps the old whole-tree behaviour."""
    repo = tmp_path / "single"
    (repo / "src").mkdir(parents=True)
    (repo / "README.md").write_text("docs only\n", encoding="utf-8")
    (repo / "src" / "deep.py").write_text("y = 2\n", encoding="utf-8")

    # Root holds no source of its own, so nothing is added beside the code dir.
    index = indexer.build_index(repo, out_dir=".gw")
    assert index["subsystem_count"] == 1
    only = index["entries"][0]
    assert only["path"] == "src", "a code subdir is still the subsystem"

    # Truly flat: no code subdirs at all -> the repo itself, measured in full.
    flat = tmp_path / "onefile"
    flat.mkdir()
    (flat / "main.py").write_text("x = 1\n", encoding="utf-8")
    index = indexer.build_index(flat, out_dir=".gw")
    assert index["entries"][0]["path"] == "."
    assert index["entries"][0]["shallow"] is False


def test_js_test_files_count_as_test_coverage(tmp_path: Path) -> None:
    repo = tmp_path / "flat"
    repo.mkdir()
    _flat_repo(repo)
    # compute_insights ignores subsystems with fewer than 5 files, so give each
    # enough to be considered at all.
    for i in range(5):
        (repo / f"mod{i}.js").write_text("export const x = 1;\n", encoding="utf-8")
        (repo / "pkg" / f"mod{i}.mjs").write_text("export const x = 1;\n", encoding="utf-8")

    index = indexer.build_index(repo, out_dir=".gw")
    services = [
        {"name": e["name"], "group": e["group"], "path": e["path"],
         "files": e["file_count"], "loc": e["total_loc"], "shallow": e["shallow"]}
        for e in index["entries"]
    ]
    insights = build_map.compute_insights(services, {}, {}, repo, set(), [])

    # pkg/a.test.mjs and root engine-test.js are both real suites.
    assert insights["missing_tests"] == [], insights["missing_tests"]


def test_churn_attributes_root_files_to_the_root_subsystem(tmp_path: Path) -> None:
    """`path + "/"` made the root prefix "./", which matches nothing git prints,
    so a root subsystem always looked stale and its files never showed as churn."""
    repo = tmp_path / "flat"
    repo.mkdir()
    _flat_repo(repo)
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "test")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")

    index = indexer.build_index(repo, out_dir=".gw")
    services = [
        {"name": e["name"], "group": e["group"], "path": e["path"],
         "files": e["file_count"], "loc": e["total_loc"], "shallow": e["shallow"]}
        for e in index["entries"]
    ]
    churn = build_map.compute_churn(repo, days=30)
    assert "engine.js" in churn and "pkg/index.mjs" in churn

    insights = build_map.compute_insights(services, {}, churn, repo, set(), [])
    root_name = _entry(index, ".")["name"]

    # Exactly the three root files — not pkg/'s, and not zero.
    assert insights["svc_churn"][root_name] == 3, insights["svc_churn"]
    assert insights["svc_churn"]["pkg"] == 2
    assert root_name not in insights["stale"]

    by_svc = {h["path"]: h["svc"] for h in insights["top_churn"]}
    assert by_svc["engine.js"] == root_name
    assert by_svc["pkg/index.mjs"] == "pkg"
