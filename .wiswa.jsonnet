local utils = import 'utils.libjsonnet';

{
  uses_user_defaults: true,
  // Project-specific
  package_manager: 'uv',
  private: true,
  description: 'Command line tool to generate a table of project statuses.',
  keywords: ['command line', 'project management', 'productivity', 'todo', 'task'],
  project_name: 'ultra-todo',
  version: '0.0.0',
  want_codeql: false,  // until it is public
  want_main: true,
  want_flatpak: false,
  publishing+: { flathub: 'sh.tat.ultra-todo' },
  pyproject+: {
    project+: {
      scripts: { 'gen-table': 'ultra_todo.main:main' },
    },
    tool+: {
      coverage+: {
        report+: { omit+: ['typing.py'] },
        run+: { omit+: ['typing.py'] },
      },
      mypy: {
        mypy_path: ['tests'],
      },
      pytest+: {
        ini_options+: {
          asyncio_default_fixture_loop_scope: 'function',
          asyncio_mode: 'auto',
        },
      },
      uv+: {
        'exclude-newer-package': { 'niquests-cache': false },
      },
      poetry+: {
        dependencies+: {
          anyio: utils.latestPypiPackageVersionCaret('anyio'),
          keyring: utils.latestPypiPackageVersionCaret('keyring'),
          niquests: utils.latestPypiPackageVersionCaret('niquests'),
          'niquests-cache': utils.latestPypiPackageVersionCaret('niquests-cache'),
          platformdirs: utils.latestPypiPackageVersionCaret('platformdirs'),
          tomlkit: utils.latestPypiPackageVersionCaret('tomlkit'),
        },
        group+: {
          tests+: {
            dependencies+: {
              'niquests-mock': utils.latestPypiPackageVersionCaret('niquests-mock'),
              'pytest-asyncio': utils.latestPypiPackageVersionCaret('pytest-asyncio'),
            },
          },
        },
      },
    },
  },
}
