import type {
  DataGridProps,
  GridColDef,
  GridRenderCellParams,
  GridValidRowModel,
} from '@mui/x-data-grid';
import { vi } from 'vitest';

/** Records the props of each rendered grid. */
export const gridRender = vi.fn<(props: DataGridProps) => void>();

/** Props of the most recently rendered grid. */
export const lastGridProps = () => gridRender.mock.lastCall![0];

const cellValue = (column: GridColDef, row: GridValidRowModel): unknown => {
  const raw = row[column.field] as unknown;
  return column.valueGetter
    ? (column.valueGetter as (value: unknown, row: GridValidRowModel) => unknown)(raw, row)
    : raw;
};

/**
 * Renders every row and column of a data grid as a plain table. The real grid measures its
 * container to virtualise rows and columns, and jsdom has no layout to measure.
 */
export const FakeDataGrid = (props: DataGridProps) => {
  gridRender(props);
  const { columns, getRowId, loading, rows = [] } = props;
  return (
    <table aria-busy={loading ?? false}>
      <thead>
        <tr>
          {columns.map((column) => (
            <th key={column.field}>{column.headerName}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => {
          const id = (getRowId?.(row) ?? row.id) as string;
          return (
            <tr data-id={id} key={id}>
              {columns.map((column) => {
                const value = cellValue(column, row);
                return (
                  <td data-field={column.field} key={column.field}>
                    {column.renderCell
                      ? column.renderCell({
                          field: column.field,
                          id,
                          row,
                          value,
                        } as GridRenderCellParams)
                      : String(value)}
                  </td>
                );
              })}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
};
