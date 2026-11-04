'use client';

import { createTheme } from '@mui/material/styles';
import type {} from '@mui/x-charts/themeAugmentation';
import type {} from '@mui/x-data-grid/themeAugmentation';

export const theme = createTheme({
  colorSchemes: {
    dark: { palette: { background: { default: '#0d1117', paper: '#151b23' } } },
    light: { palette: { background: { default: '#f6f8fa' } } },
  },
  cssVariables: { colorSchemeSelector: 'class' },
  shape: { borderRadius: 10 },
  typography: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
  },
});
