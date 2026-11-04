import { describe, expect, it } from 'vitest';

import { DEFAULT_HIDDEN_COLUMNS, useUIStore } from './store';

const state = () => useUIStore.getState();

describe('useUIStore', () => {
  it('updates every setting', () => {
    state().setCIFilter('failing');
    state().setColumnVisibility({ name: false });
    state().setConnection('open');
    state().setDensity('compact');
    state().setSearch('demo');
    state().setSortModel([{ field: 'name', sort: 'asc' }]);
    state().setTypeFilter(['c']);
    state().setViewMode('grid');
    state().setChatOpen(true);
    expect(state()).toMatchObject({
      chatOpen: true,
      ciFilter: 'failing',
      columnVisibility: { name: false },
      connection: 'open',
      density: 'compact',
      search: 'demo',
      sortModel: [{ field: 'name', sort: 'asc' }],
      typeFilter: ['c'],
      viewMode: 'grid',
    });
    state().resetColumns();
    expect(state().columnVisibility).toBe(DEFAULT_HIDDEN_COLUMNS);
  });

  it('closes the chat when hiding it and leaves it closed when showing it', () => {
    state().setChatOpen(true);
    state().setChatHidden(true);
    expect(state()).toMatchObject({ chatHidden: true, chatOpen: false });
    state().setChatHidden(false);
    expect(state()).toMatchObject({ chatHidden: false, chatOpen: false });
  });

  it('persists settings except the chat, connection, and search state', () => {
    state().setChatOpen(true);
    state().setConnection('open');
    state().setSearch('demo');
    state().setViewMode('grid');
    const saved = JSON.parse(localStorage.getItem('ultra-todo-ui')!);
    expect(saved.version).toBe(1);
    expect(saved.state.viewMode).toBe('grid');
    expect(saved.state).not.toHaveProperty('chatOpen');
    expect(saved.state).not.toHaveProperty('connection');
    expect(saved.state).not.toHaveProperty('search');
  });
});
