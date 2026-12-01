import React, { useState } from "react";
import { AppIcons } from "../../theme";
import { EmptyState } from "./EmptyState";
import { Modal } from "./Modal";

export interface ColumnDef<T> {
  key: string;
  header: string;
  render: (row: T) => React.ReactNode;
}

interface DataTableProps<T> {
  rows: T[];
  columns: ColumnDef<T>[];
  emptyText?: string;
  keyExtractor: (row: T, index: number) => string | number;
  maxRows?: number;
  modalTitle?: string;
  toolbar?: React.ReactNode;
}

export function DataTable<T>({
  rows,
  columns,
  emptyText = "Sin registros disponibles",
  keyExtractor,
  maxRows,
  modalTitle = "Vista completa de registros",
  toolbar,
}: DataTableProps<T>) {
  const [modalOpen, setModalOpen] = useState(false);

  const isTruncated = typeof maxRows === "number" && rows.length > maxRows;
  const visibleRows = isTruncated ? rows.slice(0, maxRows) : rows;
  const ExpandIcon = AppIcons.actions.expand;

  const renderTable = (items: T[]) =>
    !items.length ? (
      <EmptyState title={emptyText} />
    ) : (
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              {columns.map((col) => (
                <th key={col.key}>{col.header}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {items.map((row, idx) => (
              <tr key={keyExtractor(row, idx)}>
                {columns.map((col) => (
                  <td key={col.key}>{col.render(row)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );

  return (
    <div>
      {toolbar}
      {renderTable(visibleRows)}

      {typeof maxRows === "number" && rows.length > 0 && (
        <div className="table-footer">
          <span>
            Mostrando {visibleRows.length} de {rows.length} registros
          </span>
          {rows.length > maxRows && (
            <button type="button" className="btn" onClick={() => setModalOpen(true)}>
              <ExpandIcon size={13} /> Ver todo ({rows.length})
            </button>
          )}
        </div>
      )}

      <Modal open={modalOpen} title={`${modalTitle} (${rows.length})`} maxWidth={1120} onClose={() => setModalOpen(false)}>
        {toolbar}
        {renderTable(rows)}
      </Modal>
    </div>
  );
}
