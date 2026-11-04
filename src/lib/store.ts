'use client';

import type { GridColumnVisibilityModel, GridDensity, GridSortModel } from '@mui/x-data-grid';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

export type ViewMode = 'grid' | 'table';
export type ConnectionState = 'closed' | 'connecting' | 'open';
export type CIFilter = 'all' | 'failing' | 'passing';

export const DEFAULT_HIDDEN_COLUMNS: GridColumnVisibilityModel = {
  created_at: false,
  default_branch: false,
  description: false,
  docs_url: false,
  forks: false,
  has_man_page: false,
  language: false,
  last_run_at: false,
  refreshed_at: false,
  size: false,
  topics: false,
  watchers: false,
};

interface UIState {
  chatHidden: boolean;
  chatOpen: boolean;
  ciFilter: CIFilter;
  columnVisibility: GridColumnVisibilityModel;
  connection: ConnectionState;
  density: GridDensity;
  resetColumns: () => void;
  search: string;
  setChatHidden: (hidden: boolean) => void;
  setChatOpen: (open: boolean) => void;
  setCIFilter: (filter: CIFilter) => void;
  setColumnVisibility: (model: GridColumnVisibilityModel) => void;
  setConnection: (state: ConnectionState) => void;
  setDensity: (density: GridDensity) => void;
  setSearch: (search: string) => void;
  setSortModel: (model: GridSortModel) => void;
  setTypeFilter: (types: string[]) => void;
  setViewMode: (mode: ViewMode) => void;
  sortModel: GridSortModel;
  typeFilter: string[];
  viewMode: ViewMode;
}

export const useUIStore = create<UIState>()(
  persist(
    (set) => ({
      chatHidden: false,
      chatOpen: false,
      ciFilter: 'all',
      columnVisibility: DEFAULT_HIDDEN_COLUMNS,
      connection: 'connecting',
      density: 'standard',
      resetColumns: () => set({ columnVisibility: DEFAULT_HIDDEN_COLUMNS }),
      search: '',
      setChatHidden: (chatHidden) =>
        set(chatHidden ? { chatHidden, chatOpen: false } : { chatHidden }),
      setChatOpen: (chatOpen) => set({ chatOpen }),
      setCIFilter: (ciFilter) => set({ ciFilter }),
      setColumnVisibility: (columnVisibility) => set({ columnVisibility }),
      setConnection: (connection) => set({ connection }),
      setDensity: (density) => set({ density }),
      setSearch: (search) => set({ search }),
      setSortModel: (sortModel) => set({ sortModel }),
      setTypeFilter: (typeFilter) => set({ typeFilter }),
      setViewMode: (viewMode) => set({ viewMode }),
      sortModel: [{ field: 'score', sort: 'desc' }],
      typeFilter: [],
      viewMode: 'table',
    }),
    {
      name: 'ultra-todo-ui',
      partialize: ({ chatOpen: _chatOpen, connection: _connection, search: _search, ...rest }) =>
        rest,
      storage: createJSONStorage(() => localStorage),
      version: 1,
    },
  ),
);
