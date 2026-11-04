import { expect, it } from 'vitest';

import { projectHref } from './links';

it('links to the project page with an encoded name', () => {
  expect(projectHref('owner/demo')).toBe('/project/?repo=owner%2Fdemo');
});
