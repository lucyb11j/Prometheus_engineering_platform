import React from "react";

export const LoadingState: React.FC<{ label?: string }> = ({ label = "Cargando indicadores..." }) => (
  <div style={{ display: "grid", gap: 14, padding: "12px 0" }}>
    <div className="kpi-grid">
      {[1, 2, 3, 4].map((n) => (
        <div key={n} className="card skeleton-card" style={{ height: 104 }} />
      ))}
    </div>
    <div style={{ textAlign: "center", fontSize: 13, color: "var(--text-muted)" }}>{label}</div>
  </div>
);
