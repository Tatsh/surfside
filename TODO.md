# Ultra FOSS to-do list

- [x] Wakapi: is this working at all? not sending to WakaTime
- [ ] Tatsh profile on GitHub: clone very old 0-5 starred projects (Sutra, etc) to local,
      tar.zst the dir, then delete project on GitHub
- [ ] Tatsh profile on GitHub: clone rest of projects as mirrors on GitLab
- [ ] Tatsh profile on GitHub: clone projects to local git.tat.sh
  - [ ] Automate updating local mirrors
- [ ] KnockKnock: add ability to disable update check at configure-time
- [ ] KnockKnock: send PR with above changes
- [ ] devmgmt: finish device tree and dialog functionality, release first version
- [x] facetime-clear-badge: is this released on NPM?
- [x] gentoo-livecheck: move livecheck stuff in upkeep to here as a normal Python package
- [x] gmail-archiver: make into proper Python package
- [x] itunes-clear-orphaned: is this released on NPM?
- [x] jxa-lib: make into a real NPM package
- [x] kate-wakatime: change to calling wakatime-cli, remove old code
- [x] kate-wakatime: format to 100 columns
- [x] minchoc: implement search support
- [ ] open-in-mpv: installer for Windows (downloads mpv if not in PATH, etc)
- [x] pychoco: implement `search`
- [ ] re3-installer: GUI version?
- [x] sudo-touchid: archive
- [ ] tatsh-overlay: add test phases to all relevant ebuilds
- [ ] tatsh: make a proper readme.md for profile page
- [ ] tatsh.github.io: show something here. Use React, etc
- [x] unattend: synchronise with upstream
- [x] upkeep: make tests pass when run via Portage
- [x] vapoursynth-fsrcnn-ncnn-vulkan: add conditionals for Linux build in CMakeLists
- [x] vapoursynth-fsrcnn-ncnn-vulkan: fix setting include path for both system and non-system libs
- [ ] VapourSynth-Real-ESRGAN-ncnn-vulkan: update readme
- [ ] VapourSynth-Real-ESRGAN-ncnn-vulkan: build in CI for all platforms, upload releases
- [x] vapoursynth-fsrcnn-ncnn-vulkan: open PR
- [ ] winpbcopy: add to MSYS2 packages, Chocolatey? WinGet? Scoop?
  - [x] [MSYS2](https://github.com/msys2/MINGW-packages/pull/25475)
  - [ ] Chocolatey:
  - [ ] WinGet:
  - [ ] Scoop extras:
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
      Scoop extras?
  - [x] [MSYS2](https://github.com/msys2/MINGW-packages/pull/25482)
  - [ ] Chocolatey:
  - [ ] WinGet:
  - [ ] Scoop extras:
- [x] winprefs: After 0.3.0: C# tests
- [x] winprefs: After 0.3.0: C# tests in CI
- [ ] winprefs: After 0.3.3: Configurable ignorelist
- [x] winprefs: After 0.3.0: Fix ASAN issues
- [x] xirvik-tools: add commands to install services (user-level, launchd and systemd)
- [ ] xirvik-tools: add command to download untracked files
- [x] xirvik-tools: add `edit_torrent` API (POST to `/rtorrent/plugins/edit/action.php`)
- [ ] yt-dlp: migrate youtube-dl PRs to yt-dlp
- [ ] all Python projects: release .exe and other stand-alone binaries made pyinstaller
- [ ] all projects: add `CONTRIBUTING.md`
