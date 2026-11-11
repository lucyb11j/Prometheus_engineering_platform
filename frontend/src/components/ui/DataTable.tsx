import React, { useEffect, useState } from "react";
import { Maximize2, X } from "lucide-react";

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

  useEffect(() => {
    if (!modalOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setModalOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [modalOpen]);

  const isTruncated = typeof maxRows === "number" && rows.length > maxRows;
  const visibleRows = isTruncated ? rows.slice(0, maxRows) : rows;

  const renderTable = (items: T[]) =>
    !items.length ? (
      <div style={{ padding: "24px 0", textAlign: "center", color: "var(--text-muted)", fontSize: 13 }}>
        {emptyText}
      </div>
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
              <Maximize2 size={13} /> Ver todo ({rows.length})
            </button>
          )}
        </div>
      )}

      {modalOpen && (
        <div className="modal-backdrop" onClick={() => setModalOpen(false)}>
          <div className="modal-panel modal-panel-wide" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
              <h3 style={{ margin: 0, fontSize: 17 }}>
                {modalTitle} ({rows.length})
              </h3>
              <button type="button" className="btn" onClick={() => setModalOpen(false)}>
                <X size={14} /> Cerrar
              </button>
            </div>
            {toolbar}
            {renderTable(rows)}
          </div>
        </div>
      )}
    </div>
  );
}
