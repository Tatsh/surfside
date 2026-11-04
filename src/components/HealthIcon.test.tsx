import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { ConclusionIcon, HealthIcon } from './HealthIcon';

describe('HealthIcon', () => {
  it.each([
    ['failure', 'CancelIcon'],
    ['none', 'HelpOutlineOutlinedIcon'],
    ['running', 'PendingIcon'],
    ['success', 'CheckCircleIcon'],
  ] as const)('shows the %s icon', (health, testId) => {
    render(<HealthIcon health={health} />);
    expect(screen.getByTestId(testId)).toBeInTheDocument();
  });

  it('labels the icon with a tooltip title', () => {
    render(<HealthIcon health="success" title="All good" />);
    expect(screen.getByLabelText('All good')).toHaveAttribute('data-testid', 'CheckCircleIcon');
  });
});

describe('ConclusionIcon', () => {
  it.each([
    ['success', undefined, 'success', 'CheckCircleIcon'],
    ['', undefined, 'no runs', 'HelpOutlineOutlinedIcon'],
    ['', 'in_progress', 'in progress', 'PendingIcon'],
    ['failure', 'completed', 'failure', 'CancelIcon'],
  ])('labels %j with status %j as %j', (conclusion, status, label, testId) => {
    render(<ConclusionIcon conclusion={conclusion} status={status} />);
    expect(screen.getByLabelText(label)).toHaveAttribute('data-testid', testId);
  });
});
