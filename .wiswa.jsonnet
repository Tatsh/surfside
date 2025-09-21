(import 'defaults.libjsonnet') + {
  // Project-specific
  description: 'Command line tool to generate a table of project statuses.',
  keywords: ['command line', 'project management', 'productivity', 'todo', 'task'],
  project_name: 'ultra-todo',
  version: '0.0.0',
  want_codeql: false,  // until it is public
  want_main: true,
  want_docs: false,
  want_tests: false,
  pyproject+: {
    project+: {
      scripts: { 'gen-table': 'ultra_todo.main:main' },
    },
    tool+: {
      poetry+: {
        dependencies+: {
          keyring: '^' + std.native('latestPypiPackageVersion')('keyring'),
          requests: '^' + std.native('latestPypiPackageVersion')('requests'),
        },
        group+: {
          dev+: {
            dependencies+: {
              'types-requests': '^' + std.native('latestPypiPackageVersion')('types-requests'),
            },
          },
        },
      },
    },
  },
  copilot: {
    intro: 'ultra-todo is a command line tool to generate a table of project statuses.',
  },
  // Common
  authors: [
    {
      'family-names': 'Udvare',
      'given-names': 'Andrew',
      email: 'audvare@gmail.com',
      name: '%s %s' % [self['given-names'], self['family-names']],
    },
  ],
  local funding_name = '%s2' % std.asciiLower(self.github_username),
  github_username: 'Tatsh',
  github+: {
    funding+: {
      ko_fi: funding_name,
      liberapay: funding_name,
      patreon: funding_name,
    },
  },
}
