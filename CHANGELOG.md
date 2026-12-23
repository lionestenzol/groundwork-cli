# Changelog

All notable changes to `groundwork` (`gw`) are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); versions follow SemVer.

## [Unreleased]

### Fixed
- **Flat repos lost their root-level source.** `discover_systems()` returned only
  top-level code dirs, falling back to the repo itself *only* when there were none —
  so a repo whose engine sits at the root alongside a couple of subdirectories had
  that engine dropped from the index entirely. The root's own files now become a
  subsystem beside the subdirectory ones, measured shallowly (entry `"shallow": true`)
  so nothing is counted twice. A repo with no source at its root is unchanged.
- **JS/TS test files other than `*.test.ts` were invisible.** `compute_insights()`
  matched only `test_*.py`, `*_test.py`, `*.test.ts`, `*.test.tsx` and `*.spec.ts`,
  so a subsystem tested with `node --test` (`*.test.mjs`) was reported as having no
  test coverage at all. The pattern list now covers the `.js/.jsx/.mjs/.cjs/.ts/.tsx`
  test and spec conventions, `*-test.js`, and `*_test.go` / `*_test.rs`; `spec/` and
  `specs/` join the recognised test dirs.
- **Churn never attributed to a root subsystem.** The prefix was built as
  `path + "/"`, which for a root subsystem is `"./"` and matches nothing `git log`
  prints — so such a subsystem always read as stale and none of its files could
  surface as hotspots. Attribution now goes through one `in_subsystem()` helper,
  and nested subsystems are matched most-specific-first.

### Added
- `tests/test_discovery.py` — each of the three fixes pinned against a real tree.

## [0.1.0] — 2026-06-25

Initial release. Standalone recon → map → plan CLI for any repo.

### Added
- **`gw index`** — `system-index.json` (subsystems, language, deps/ports) via `indexer.py`.
- **`gw map`** — interactive `system-map.html` (Cytoscape graph, file tree, source
  previews) via `build_map.py`; vendors its assets for offline render.
- **`gw plan`** — `plan.md` with proof-gated Definitions of Done via `planner.py`;
  findings (untested/stale/high-churn subsystems) derived first-hand from fs + git.
- **`gw run`** — the full pipeline. **`gw doctor`** — accelerator/LLM readiness report.
- Shared options `--out`, `--groups`; `--open` (map/run), `--fest` (plan/run).
- Deterministic-first: needs only Python ≥3.10 + git. Optional accelerators
  (`fest`, `rg`, `fd`, `ctags`, `es`) auto-detected, never required.

### Notes
- Lifted from Pre Atlas audit tooling (`audit/build_system_index.py` +
  `audit/imports/_build_map.py`), de-hardcoded to run against any repo.

### Roadmap
- Inter-subsystem dependency edges (import-graph inference).
- Full fest task-file population from `plan.md`.
- Single-binary distribution (PyInstaller / Nuitka).
