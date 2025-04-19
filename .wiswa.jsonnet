(import 'defaults.libjsonnet') + {
  // Project-specific
  description: 'No description yet.',
  keywords: ['command line'],
  project_name: 'ultra-todo',
  version: '0.0.0',
  want_main: true,
  want_docs: false,
  want_tests: false,
  citation+: {
    'date-released': '2025-04-19',
  },
  pyproject+: {
    project+: {
      scripts: { 'gen-table': 'ultra_todo.main:main' },
    },
    tool+: {
      poetry+: {
        dependencies+: {
          click: '^8.1.8',
          keyring: '^25.5.0',
          requests: '^2.32.3',
        },
        group+: {
          dev+: {
            dependencies+: {
              'types-requests': '^2.32.0.20250328',
            },
          },
        },
      },
    },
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
