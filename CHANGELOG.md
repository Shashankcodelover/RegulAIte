# Changelog

All notable changes to **RegulAIte** are documented in this file.
This project follows [Semantic Versioning](https://semver.org/).

## [1.0.1] - 2026-12-21

### Added
- Installable Python CLI and library packaging (`pyproject.toml`, `regulaite = "backend.cli:main"`).
- Reusable composite GitHub Action (`action.yml`) for running deterministic risk and Z3 contradiction gates in CI.
- GitHub Actions PyPI Trusted Publishing workflow (`.github/workflows/publish.yml`) using OIDC (`id-token: write`) with `twine check --strict`.
- CLI usage documentation in `README.md`.

### Changed
- Normalized `.gitignore` to UTF-8 and added ignore rules for local scratch and generated reports.
- Fixed clone URL in `README.md` (`RegulAIte.git`).

### Removed
- Stray scratch artifacts (`.trash_bin/`, `linkedin/`, `extracted_styles.txt`, `regulaite_verified.txt`, `qa_report_*.md`).

## [1.0.0] - 2026-12-20

### Added
- 5-Agent legal document auditing pipeline (`backend/`), Z3 SMT formal contradiction verification, and FastAPI server.
- Deterministic unit tests for backend core, Z3 logic, CLI (`tests/test_cli.py`), and 50 user contract scenarios (`test_fifty_user_cases.py`).
- GitHub Actions CI (`python-check` + `frontend-build`), `MIT` license, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, and Dependabot configuration.
