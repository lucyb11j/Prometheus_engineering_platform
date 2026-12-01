import React, { useState } from "react";

export type KpiTone = "primary" | "success" | "warning" | "danger";

export interface KpiCardProps {
  label: string;
  value: string;
  hint?: string;
  tone?: KpiTone;
  // Cara trasera interactiva (Flip al pasar el cursor, tocar o pulsar Enter/Espacio)
  backTitle?: string;
  backDetails?: Array<{ label: string; value: string; color?: string }>;
  backFormula?: string;
}

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  hint,
  tone = "primary",
  backTitle,
  backDetails,
  backFormula,
}) => {
  const [flipped, setFlipped] = useState(false);
  const hasBack = Boolean(backDetails && backDetails.length > 0) || Boolean(backFormula);

  if (!hasBack) {
    return (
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
  }

  return (
    <div
      className={`kpi-flip-container kpi-card-${tone}${flipped ? " is-flipped" : ""}`}
      role="button"
      tabIndex={0}
      aria-pressed={flipped}
      aria-label={`${label}: ${value}. Pulsa para ver detalle y fórmula`}
      onClick={() => setFlipped((prev) => !prev)}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          setFlipped((prev) => !prev);
        }
      }}
      style={{ cursor: "pointer" }}
    >
      <div className="kpi-flip-inner">
        {/* CARA FRONTAL */}
        <div className="kpi-flip-front">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ fontSize: 11, color: "var(--text-muted)", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.04em" }}>
              {label}
            </div>
            <span className="kpi-flip-hint-badge" title="Pasa el mouse o haz clic para voltear">⟲ Detalle</span>
          </div>
          <div style={{ fontSize: 24, fontWeight: 700, marginTop: 6, color: "var(--text)" }}>{value}</div>
          {hint && (
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 5 }}>{hint}</div>
          )}
        </div>

        {/* CARA TRASERA (VOLTEADA 180 DEG) */}
        <div className="kpi-flip-back">
          <div style={{ fontSize: 11, fontWeight: 700, color: "var(--primary)", textTransform: "uppercase", marginBottom: 6 }}>
            {backTitle || "Desglose Analítico"}
          </div>
          {backDetails && (
            <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
              {backDetails.map((item, idx) => (
                <div key={idx} style={{ display: "flex", justifyContent: "space-between", fontSize: 11 }}>
                  <span style={{ color: "var(--text-muted)" }}>{item.label}:</span>
                  <strong style={{ color: item.color || "var(--text)" }}>{item.value}</strong>
                </div>
              ))}
            </div>
          )}
          {backFormula && (
            <div style={{ marginTop: 6, paddingTop: 4, borderTop: "1px dashed var(--border)", fontSize: 10, color: "var(--text-muted)" }}>
              Fórmula: <code>{backFormula}</code>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
