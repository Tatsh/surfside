<!-- markdownlint-configure-file {"MD024": { "siblings_only": true } } -->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `__all__` exports to all modules
- Comprehensive test suite with 100% coverage (`test_dataclasses`, `test_main`, `test_markdown`,
  `test_project`, `test_utils`)
- `requests-mock` test dependency
- `github_username` required field to `UltraTodoConfig` for configuring the GitHub username instead
  of relying on a hardcoded value

### Changed

- Replaced all hardcoded `Tatsh`/`tatsh` references in `dataclasses.py`, `markdown.py`, and
  `utils.py` with the configurable `github_username` field from `UltraTodoConfig`
- Default config generation in `main.py` now produces an empty string placeholder for `str` fields

### Removed

- `checks` module (badge checking and changelog link checking moved to another project)
- `project` module (`project_is_stubs_only` merged into `dataclasses.py`)
- `get_fixed_badges_markdown` from `markdown` module
- `get_fixed_badges_rest` and `_check_uses_bascom` from `utils` module
- `do_extra_checks` environment variable and all extra check logic from `UltraTodo`
- `badge_exceptions` from `UltraTodoConfig`

### Fixed

- Default config generation in `main.py` where `{{...}}` (set containing a dict comprehension) was
  incorrectly used instead of `{...}` (dict comprehension)

## [0.0.1] - 2025-00-00

First version.

[unreleased]: https://github.com/Tatsh/ultra-todo/-/compare/v0.0.1...HEAD
