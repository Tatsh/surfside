local utils = import 'utils.libjsonnet';

{
  uses_user_defaults: true,
  // Project-specific
  package_manager: 'uv',
  description: 'Live dashboard that continuously checks the health of GitHub projects.',
  keywords: ['continuous integration', 'dashboard', 'github', 'monitoring', 'project health'],
  project_name: 'surfside',
  version: '0.1.0',
  security_policy_supported_versions: { '0.1.x': ':white_check_mark:' },
  want_codeql: false,  // until it is public
  want_main: true,
  has_multiple_entry_points: true,
  want_flatpak: false,
  publishing+: { flathub: 'sh.tat.surfside' },
  snapcraft+: { apps+: { surfside+: { command: 'bin/surfside-backend' } } },
  gitignore+: ['/.next/', '/coverage/', '/next-env.d.ts', '/out/'],
  prettierignore+: ['*.mako', '/.next/', '/coverage/', '/next-env.d.ts', '/out/'],
  package_json+: {
    bin: { 'surfside-frontend': 'bin/surfside-frontend.mjs' },
    files+: ['.next/standalone', 'bin'],
    dependencies+: {
      '@emotion/cache': utils.latestNpmPackageVersionCaret('@emotion/cache'),
      '@emotion/react': utils.latestNpmPackageVersionCaret('@emotion/react'),
      '@emotion/styled': utils.latestNpmPackageVersionCaret('@emotion/styled'),
      '@mui/icons-material': utils.latestNpmPackageVersionCaret('@mui/icons-material'),
      '@mui/material': utils.latestNpmPackageVersionCaret('@mui/material'),
      '@mui/material-nextjs': utils.latestNpmPackageVersionCaret('@mui/material-nextjs'),
      '@mui/x-charts': utils.latestNpmPackageVersionCaret('@mui/x-charts'),
      '@mui/x-data-grid': utils.latestNpmPackageVersionCaret('@mui/x-data-grid'),
      '@simplewebauthn/browser': utils.latestNpmPackageVersionCaret('@simplewebauthn/browser'),
      '@tanstack/react-query': utils.latestNpmPackageVersionCaret('@tanstack/react-query'),
      next: utils.latestNpmPackageVersionCaret('next'),
      react: utils.latestNpmPackageVersionCaret('react'),
      'react-dom': utils.latestNpmPackageVersionCaret('react-dom'),
      'react-markdown': utils.latestNpmPackageVersionCaret('react-markdown'),
      'remark-gfm': utils.latestNpmPackageVersionCaret('remark-gfm'),
      zustand: utils.latestNpmPackageVersionCaret('zustand'),
    },
    devDependencies+: {
      '@eslint/js': utils.latestNpmPackageVersionCaret('@eslint/js'),
      '@tanstack/eslint-plugin-query':
        utils.latestNpmPackageVersionCaret('@tanstack/eslint-plugin-query'),
      '@testing-library/dom': utils.latestNpmPackageVersionCaret('@testing-library/dom'),
      '@testing-library/jest-dom':
        utils.latestNpmPackageVersionCaret('@testing-library/jest-dom'),
      '@testing-library/react': utils.latestNpmPackageVersionCaret('@testing-library/react'),
      '@testing-library/user-event':
        utils.latestNpmPackageVersionCaret('@testing-library/user-event'),
      '@types/jsdom': utils.latestNpmPackageVersionCaret('@types/jsdom'),
      '@types/node': utils.latestNpmPackageVersionCaret('@types/node'),
      '@types/react': utils.latestNpmPackageVersionCaret('@types/react'),
      '@types/react-dom': utils.latestNpmPackageVersionCaret('@types/react-dom'),
      '@vitest/coverage-v8': utils.latestNpmPackageVersionCaret('@vitest/coverage-v8'),
      eslint: utils.latestNpmPackageVersionCaret('eslint'),
      'eslint-config-next': utils.latestNpmPackageVersionCaret('eslint-config-next'),
      'eslint-plugin-perfectionist':
        utils.latestNpmPackageVersionCaret('eslint-plugin-perfectionist'),
      'eslint-plugin-react': utils.latestNpmPackageVersionCaret('eslint-plugin-react'),
      globals: utils.latestNpmPackageVersionCaret('globals'),
      jiti: utils.latestNpmPackageVersionCaret('jiti'),
      jsdom: utils.latestNpmPackageVersionCaret('jsdom'),
      typescript: 'npm:@typescript/typescript6@^6.0.2',
      'typescript-eslint': utils.latestNpmPackageVersionCaret('typescript-eslint'),
      vite: utils.latestNpmPackageVersionCaret('vite'),
      vitest: utils.latestNpmPackageVersionCaret('vitest'),
    },
    scripts+: {
      'build:web': 'next build && cp -R .next/static .next/standalone/.next/',
      'dev:api': 'uv run --extra postgres surfside-backend --reload',
      'dev:web': 'next dev --turbopack',
      'lint:web': 'eslint',
      qa: std.join(' && ', [
        'yarn mypy .',
        'yarn pyright',
        'uv run ty check',
        'yarn ruff .',
        'yarn typecheck:web',
        'yarn lint:web',
        'yarn check-spelling',
        'yarn check-formatting',
      ]),
      'test:web': 'vitest run',
      'test:web:cov': 'vitest run --coverage',
      'typecheck:web': 'tsc6 --noEmit',
    },
  },
  pyproject+: {
    project+: {
      scripts: {
        'surfside-backend': 'surfside.web.main:main',
        'surfside-db': 'surfside.web.db_main:main',
      },
    },
    tool+: {
      coverage+: {
        report+: { fail_under: 100, omit+: ['typing.py'] },
        run+: { concurrency: ['greenlet', 'thread'], omit+: ['typing.py'] },
      },
      ruff+: { 'extend-exclude': ['**/migrations/**'] },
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
          aiosqlite: utils.latestPypiPackageVersionCaret('aiosqlite'),
          aiomysql: {
            optional: true,
            version: utils.latestPypiPackageVersionCaret('aiomysql'),
          },
          alembic: utils.latestPypiPackageVersionCaret('alembic'),
          anthropic: utils.latestPypiPackageVersionCaret('anthropic'),
          anyio: utils.latestPypiPackageVersionCaret('anyio'),
          asyncpg: {
            optional: true,
            version: utils.latestPypiPackageVersionCaret('asyncpg'),
          },
          cryptography: utils.latestPypiPackageVersionCaret('cryptography'),
          fastapi: utils.latestPypiPackageVersionCaret('fastapi'),
          greenlet: utils.latestPypiPackageVersionCaret('greenlet'),
          keyring: utils.latestPypiPackageVersionCaret('keyring'),
          niquests: utils.latestPypiPackageVersionCaret('niquests'),
          'niquests-cache': utils.latestPypiPackageVersionCaret('niquests-cache'),
          platformdirs: utils.latestPypiPackageVersionCaret('platformdirs'),
          pyyaml: utils.latestPypiPackageVersionCaret('pyyaml'),
          sqlmodel: utils.latestPypiPackageVersionCaret('sqlmodel'),
          'sse-starlette': utils.latestPypiPackageVersionCaret('sse-starlette'),
          tomlkit: utils.latestPypiPackageVersionCaret('tomlkit'),
          webauthn: utils.latestPypiPackageVersionCaret('webauthn'),
          uvicorn: {
            extras: ['standard'],
            version: utils.latestPypiPackageVersionCaret('uvicorn'),
          },
        },
        extras: {
          mysql: ['aiomysql'],
          postgres: ['asyncpg'],
        },
        group+: {
          dev+: {
            dependencies+: {
              'types-pyyaml': utils.latestPypiPackageVersionCaret('types-pyyaml'),
            },
          },
          tests+: {
            dependencies+: {
              httpx: utils.latestPypiPackageVersionCaret('httpx'),
              'niquests-mock': utils.latestPypiPackageVersionCaret('niquests-mock'),
              'pytest-asyncio': utils.latestPypiPackageVersionCaret('pytest-asyncio'),
            },
          },
        },
      },
    },
  },
}
