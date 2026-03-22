local utils = import 'utils.libjsonnet';

{
  // Project-specific
  package_manager: 'uv',
  private: true,
  description: 'Command line tool to generate a table of project statuses.',
  keywords: ['command line', 'project management', 'productivity', 'todo', 'task'],
  project_name: 'ultra-todo',
  version: '0.0.0',
  want_codeql: false,  // until it is public
  want_main: true,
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
      poetry+: {
        dependencies+: {
          keyring: utils.latestPypiPackageVersionCaret('keyring'),
          platformdirs: utils.latestPypiPackageVersionCaret('platformdirs'),
          requests: utils.latestPypiPackageVersionCaret('requests'),
          tomlkit: utils.latestPypiPackageVersionCaret('tomlkit'),
        },
        group+: {
          dev+: {
            dependencies+: {
              'types-requests': utils.latestPypiPackageVersionCaret('types-requests'),
            },
          },
          tests+: {
            dependencies+: {
              'requests-mock': utils.latestPypiPackageVersionCaret('requests-mock'),
            },
          },
        },
      },
    },
  },
  copilot+: {
    intro: 'ultra-todo is a command line tool to generate a table of project statuses.',
  },
}
