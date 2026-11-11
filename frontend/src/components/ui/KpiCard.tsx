import React from "react";

export type KpiTone = "primary" | "success" | "warning" | "danger";

interface KpiCardProps {
  label: string;
  value: string;
  hint?: string;
  tone?: KpiTone;
}

export const KpiCard: React.FC<KpiCardProps> = ({ label, value, hint, tone = "primary" }) => (
  <div className={`card kpi-card kpi-card-${tone}`}>
    <div style={{ fontSize: 11, color: "var(--text-muted)", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.04em" }}>
      {label}
    </div>
    <div style={{ fontSize: 24, fontWeight: 700, marginTop: 6, color: "var(--text)" }}>{value}</div>
    {hint && (
      <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 5 }}>{hint}</div>
    )}
  </div>
);
