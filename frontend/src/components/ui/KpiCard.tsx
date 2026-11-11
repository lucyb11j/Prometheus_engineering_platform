import React from "react";

interface KpiCardProps {
  label: string;
  value: string;
  hint?: string;
}

export const KpiCard: React.FC<KpiCardProps> = ({ label, value, hint }) => (
  <div className="card">
    <div style={{ fontSize: 12, color: "var(--text-muted)", fontWeight: 600, textTransform: "uppercase" }}>
      {label}
    </div>
    <div style={{ fontSize: 26, fontWeight: 700, marginTop: 6 }}>{value}</div>
    {hint && (
      <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 4 }}>{hint}</div>
    )}
  </div>
);

