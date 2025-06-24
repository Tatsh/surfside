# Ultra FOSS to-do list

- [ ] Wakapi: is this working at all? not sending to WakaTime
- [ ] Tatsh profile on GitHub: clone very old 0-5 starred projects (Sutra, etc) to local,
      tar.zst the dir, then delete project on GitHub
- [ ] Tatsh profile on GitHub: clone rest of projects as mirrors on GitLab
- [ ] Tatsh profile on GitHub: clone projects to local git.tat.sh
  - [ ] Automate updating local mirrors
- [ ] KnockKnock: add ability to disable update check at configure-time
- [ ] KnockKnock: send PR with above changes
- [ ] devmgmt: finish device tree and dialog functionality, release first version
- [ ] facetime-clear-badge: is this released on NPM?
- [x] gentoo-livecheck: move livecheck stuff in upkeep to here as a normal Python package
- [ ] gmail-archiver: make into proper Python package
- [ ] itunes-clear-orphaned: is this released on NPM?
- [ ] jxa-lib: make into a real NPM package
- [ ] kate-wakatime: change to calling wakatime-cli, remove old code
- [ ] kate-wakatime: format to 100 columns
- [x] minchoc: implement search support
- [ ] open-in-mpv: move extension code to its own repository
- [ ] open-in-mpv: installer for Windows (downloads mpv if not in PATH, etc)
- [x] pychoco: implement `search`
- [ ] re3-installer: GUI version?
- [ ] sudo-touchid: revisit, better way to keep updated? abandon?
- [ ] tatsh-overlay: add test phases to all relevant ebuilds
- [x] tatsh: make a readme.md for profile page
- [ ] tatsh.github.io: show something here. Use React, etc
- [ ] torbrowser-launcher-mac: rework with SwiftUI
- [ ] types-portage: finish rest of types (do thsi in the Portage project)
- [x] unattend: synchronise with upstream
- [x] upkeep: make tests pass when run via Portage
- [ ] vapoursynth-fsrcnn-ncnn-vulkan: add conditionals for Linux build in CMakeLists
- [ ] vapoursynth-fsrcnn-ncnn-vulkan: fix setting include path for both system and non-system libs
- [ ] VapourSynth-Real-ESRGAN-ncnn-vulkan: update readme
- [ ] VapourSynth-Real-ESRGAN-ncnn-vulkan: build in CI for all platforms, upload releases
- [ ] vapoursynth-fsrcnn-ncnn-vulkan: open PR
- [ ] winpbcopy: add to MSYS-2 packages, Chocolatey? WinGet?
- [x] winprefs: Add `Unregister-SavePreferencesScheduledTasks`
- [x] winprefs: Build C# side in CI
- [x] winprefs: C output
- [x] winprefs: C# commands output
- [x] winprefs: Finish `RegisterSavePreferencesScheduledTask` and `UnregisterSavePreferencesScheduledTask`
      (these do not call PowerShell, they instead call a `WinMain` version of `winprefs.exe`
      directly that is hidden). See [example](https://stackoverflow.com/questions/7394806/creating-scheduled-tasks)
- [x] winprefs: Hook native code into PowerShell version (DLL?)
- [x] winprefs: Make CI build using MinGW under Ubuntu
- [x] winprefs: PowerShell
- [x] winprefs: Set up C# formatter
- [x] winprefs: Add help information to cmdlets. See [Helps](https://github.com/nightroman/Helps)
- [x] winprefs: Correctly set error information instead of using `throw new Exception()`
- [x] winprefs: Fix CodeQL
- [x] winprefs: Publish 0.3.0 on gallery that uses native version
- [x] winprefs: Replace all `_spawnlp` and similar with `CreateProcess(..., CREATE_NO_WINDOW, ...)`
- [ ] winprefs: Add native EXEs to [MSYS-2 packages](https://www.msys2.org/wiki/Creating-Packages/#send-pr),
      [Chocolatey](https://github.com/chocolatey-community/chocolatey-packages/blob/master/CONTRIBUTING.md#conventions--guidelines)?
      [WinGet](https://github.com/microsoft/winget-pkgs?tab=readme-ov-file#submitting-a-package)?
- [x] winprefs: After 0.3.0: C# tests
- [ ] winprefs: After 0.3.0: C# tests in CI
- [ ] winprefs: After 0.3.0: Configurable ignorelist
- [ ] winprefs: After 0.3.0: Figure out issue with Winegcc for release after 0.3.0. File bug if necessary.
- [ ] winprefs: After 0.3.0: Fix ASAN issues
- [ ] xirvik-tools: add commands to install services (user-level, launchd and systemd)
- [ ] xirvik-tools: add command to download untracked files
- [ ] xirvik-tools: add `edit_torrent` API (POST to `/rtorrent/plugins/edit/action.php`)
- [ ] yt-dlp: migrate youtube-dl PRs to yt-dlp
- [ ] all Python projects: release .exe and other stand-alone binaries made pyinstaller
