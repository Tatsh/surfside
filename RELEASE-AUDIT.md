<!-- markdownlint-disable-file MD013 -->

# Release-readiness audit

Generated 2026-05-06 from `TABLE.md`. Each candidate has at least one commit since its latest
version-style tag. Skipped: 6 projects with zero commits since their tag (`browserchooser`,
`facetime-clear-badge`, `freeband`, `hwview`, `itunes-clear-orphaned`, `jxa-types`) and 4 untagged
repos (`Tatsh`, `ports`, `tatsh-overlay`, `tatsh.github.io`).

**Summary: 26 Yes, 21 No (out of 47 candidates).**

| Project                      | Latest tag | Commits | Release? | Reason                                                                                                           |
| ---------------------------- | ---------- | ------- | -------- | ---------------------------------------------------------------------------------------------------------------- |
| archiver-stats               | v0.0.1     | 11      | No       | Entirely `cruft: update` regen, dependabot dev bumps, and `docs.conf` refreshes with no user-facing change.      |
| baldwin                      | v0.1.0     | 15      | Yes      | `workflows/appimage: exclude hgit and use project name in filename` adjusts AppImage packaging.                  |
| bascom                       | v0.1.3     | 2       | No       | Only `docs.conf: update intersphinx mapping and fix repo icon` plus `security: update supported versions`.       |
| bfcodec                      | v0.0.5     | 2       | Yes      | `project: pin Flatpak and Snap to v0.0.5` and `cmakelists: include build type in MSVC CPack file name`.          |
| bincookie                    | v0.1.8     | 2       | No       | Only `[pre-commit.ci] pre-commit autoupdate` and `project: add Tests and Coverage badges`.                       |
| bpmdetect                    | v0.8.11    | 34      | Yes      | `project: add Snap packaging` plus AppImage Qt-plugin bundling and aarch64 builds materially help users.         |
| clem2itunes                  | v0.1.4     | 4       | Yes      | Production `click` bumped 8.3.2 to 8.3.3 in the production group, affecting installed pins.                      |
| cz-path                      | v0.0.7     | 6       | Yes      | Library runtime dep bump `build(deps): bump gitpython in the production group` from 3.1.46 to 3.1.47.            |
| dbeaver-creds                | v0.1.0     | 5       | Yes      | `workflows/publish: attach Bash and Batch scripts to release` ships portable scripts as release assets.          |
| deltona                      | v0.2.2     | 4       | Yes      | Bumps `niquests-cache` runtime floor from `0.0.3` to `0.2.3` via `cruft: update`.                                |
| flacted                      | v0.0.3     | 5       | Yes      | Production dependency `deltona` bumped 0.1.4 to 0.2.0 (minor) alongside `click` 8.3.2 to 8.3.3.                  |
| gendisc                      | v0.1.0     | 12      | Yes      | Runtime API hardening `utils: return immutable tuples from mounts cache and sets property`.                      |
| gmail-archiver               | v0.1.0     | 6       | Yes      | Public API widened by `utils: accept mapping in log_oauth2_error` to take any `Mapping`.                         |
| hello-world-efi              | v0.0.2     | 44      | Yes      | `workflows/cmake: name release assets with version` and gated release flow ship versioned EFI/ISO assets.        |
| ifup-systemd-resolved        | v0.0.3     | 4       | No       | Workflow tag-resolution fixes and dev-dep `markdownlint-cli2` bump, no runtime changes.                          |
| installkernel-wsl            | v0.0.5     | 7       | No       | Only dev-dep bumps (`ty`, `cspell`, `mypy`, `prettier`, `pyright`), `docs.conf`, and codeql-action.              |
| instagram-archiver           | v0.4.0     | 9       | No       | Only intersphinx, security, dev-dep bumps, and trivial `click`/`niquests` patch bumps; empty Unreleased.         |
| ipv6-config-update           | v0.1.2     | 2       | No       | Only `workflows/release: resolve tag from head SHA` and a `project: add Tests and Coverage badges` README tweak. |
| jxa-lib                      | v0.1.10    | 1       | No       | Sole change is `security: update supported versions`, which does not affect users of the library.                |
| jxa-lib-examples             | v0.0.5     | 173     | Yes      | `deps: bump jxa-lib` runtime bump and `tsconfig: fix moduleResolution for commonjs compat`.                      |
| kate-wakatime                | v1.5.3     | 39      | Yes      | `workflows/cmake: attestation, upload artifacts` plus `project: fix clang-format flag` ship attested binaries.   |
| livecheck                    | v0.2.2     | 7       | Yes      | User-facing bug fix `fix: honour restrict_version during package processing to filter candidates`.               |
| macprefs                     | v0.4.3     | 6       | Yes      | Production `click` bumped 8.3.2 to 8.3.3 alongside `security: update supported versions`.                        |
| makemkv-selection-translator | v0.0.8     | 2       | No       | Only `project: add Tests badge` and a Pages workflow rerun-cleanup fix.                                          |
| minchoc                      | v0.2.0     | 8       | No       | All dev tooling: pre-commit autoupdate, dependabot dev bumps, codeql action, and `docs.conf` refreshes.          |
| mkwineprefix                 | v0.1.0     | 9       | Yes      | `prefix: drop parameter mutations and widen env to Mapping` widens public API; `click` also bumped.              |
| mpv-netrc                    | v0.0.3     | 1       | No       | Only `project: add Tests and Coverage badges`, no user-facing changes.                                           |
| mutt-oauth2                  | v0.2.0     | 7       | Yes      | Production `click` bumped 8.3.2 to 8.3.3 alongside `security: update supported versions`.                        |
| niquests-cache               | v0.2.4     | 3       | No       | Only `cruft: update`, `docs.conf: update intersphinx mapping`, and `security: update supported versions`.        |
| open-in-mpv                  | v0.2.3     | 6       | Yes      | Production `click` bumped 8.3.2 to 8.3.3 in the production group, affecting installed pins.                      |
| patreon-archiver             | v0.3.0     | 8       | Yes      | Production `click` bumped 8.3.2 to 8.3.3 in the production group, affecting installed pins.                      |
| portage-stubs                | v0.0.9     | 5       | No       | Only dev-dep bumps (`ruff`, `ty`, `mypy`, `cspell`, `prettier`) and a `cruft: update`.                           |
| pppps2pc                     | v0.1.3     | 1       | No       | Sole change is `docs.conf: update intersphinx mapping`, an internal Sphinx documentation tweak.                  |
| pychoco                      | v0.1.7     | 3       | No       | Only `cz-path` dev-dep bump and intersphinx refresh; no runtime or packaging changes.                            |
| pydbus-stubs                 | v0.0.4     | 2       | No       | Only dev-dep bumps in the development group (`markdownlint-cli2`, `mypy`, `ruff`, `ty`).                         |
| re3-installer                | v0.2.5     | 4       | Yes      | `src: bundle non-system runtime dependencies on Windows and Apple` fixes installer bundling on MSVC and macOS.   |
| ripcd                        | v0.0.2     | 10      | Yes      | Production `click` bumped 8.3.2 to 8.3.3 plus typing widening in MusicBrainz response casts.                     |
| torbrowser-launcher-mac      | v0.1.0     | 53      | Yes      | `cmake: bundle Windows runtime DLLs for non-MinGW toolchains` plus packaging and CMake fixes affect users.       |
| upkeep                       | v1.7.1     | 3       | No       | Only dev-dep bump (`cz-path`), intersphinx mapping, and security supported versions; empty Unreleased.           |
| usps-track                   | v0.0.5     | 5       | No       | Only pre-commit autoupdate, intersphinx mapping, and security supported versions.                                |
| vcrtool                      | v0.0.3     | 8       | Yes      | `workflows/appimage: exclude capture-stereo and use project name in dist` changes packaging output.              |
| winpbcopy                    | v0.0.6     | 3       | No       | Only release-workflow tag-resolution fixes and `project: add Tests and Coverage badges`.                         |
| winprefs                     | v0.4.1     | 1       | Yes      | `workflows/publish-gallery: fix never-matching push-event gate` restores PowerShell Gallery uploads.             |
| wiswa                        | v0.3.3     | 6       | Yes      | Unreleased CHANGELOG records downstream-affecting fixes such as `KDE Plasma badge now renders`.                  |
| xirvik-tools                 | v0.6.0     | 13      | Yes      | Packaging change `wiswa: pin snapcraft summary to short form` plus sdist now includes `man` pages.               |
| youtube-unofficial           | v0.4.0     | 7       | No       | Only `docs.conf` intersphinx, security supported versions, and dev-dep bumps; empty Unreleased.                  |
| yt-dlp-utils                 | v0.1.1     | 2       | No       | Only `docs.conf: update intersphinx mapping and fix repo icon` plus `security: update supported versions`.       |
