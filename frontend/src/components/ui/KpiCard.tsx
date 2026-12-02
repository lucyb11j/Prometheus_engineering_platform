import React, { useState } from "react";

export type KpiTone = "primary" | "success" | "warning" | "danger";

export interface KpiCardProps {
  label: string;
  value: string;
  hint?: string;
  tone?: KpiTone;
  // Cara trasera interactiva (Flip al pasar el cursor, tocar o pulsar Enter/Espacio)
  backTitle?: string;
  backDescription?: string;
  backDetails?: Array<{ label: string; value: string; color?: string }>;
  backFormula?: string;
}

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  hint,
  tone = "primary",
  backTitle,
  backDescription,
  backDetails,
  backFormula,
}) => {
  const [flipped, setFlipped] = useState(false);
  const hasBack = Boolean(backDetails && backDetails.length > 0) || Boolean(backFormula) || Boolean(backDescription);

  if (!hasBack) {
    return (
      <div className={`card kpi-card kpi-card-${tone}`}>
        <div
          style={{
            fontSize: 11,
            color: "var(--text-muted)",
            fontWeight: 700,
            textTransform: "uppercase",
            letterSpacing: "0.04em",
            lineHeight: 1.3,
          }}
        >
          {label}
        </div>
        <div style={{ fontSize: 23, fontWeight: 700, color: "var(--text)", lineHeight: 1.2 }}>{value}</div>
        {hint && (
          <div style={{ fontSize: 12, color: "var(--text-muted)", lineHeight: 1.35 }}>{hint}</div>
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
      aria-label={`${label}: ${value}. Pulsa para ver definición, datos clave y fórmula`}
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
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
            <div
              style={{
                fontSize: 11,
                color: "var(--text-muted)",
                fontWeight: 700,
                textTransform: "uppercase",
                letterSpacing: "0.04em",
                lineHeight: 1.3,
              }}
            >
              {label}
            </div>
            <span className="kpi-flip-hint-badge" title="Pasa el mouse o haz clic para ver fórmula">
              ⟲ Fórmula
            </span>
          </div>

          <div style={{ fontSize: 23, fontWeight: 700, color: "var(--text)", lineHeight: 1.2 }}>
            {value}
          </div>

          {hint && (
            <div style={{ fontSize: 12, color: "var(--text-muted)", lineHeight: 1.35 }}>
              {hint}
            </div>
          )}
        </div>

        {/* CARA TRASERA: QUÉ ES + DATOS IMPORTANTES + FÓRMULA (CONTENIDO 100% DENTRO DEL CAJETÍN) */}
        <div className="kpi-flip-back">
          <div>
            <div
              style={{
                fontSize: 11,
                fontWeight: 700,
                color: "var(--primary)",
                textTransform: "uppercase",
                letterSpacing: "0.03em",
                lineHeight: 1.25,
              }}
            >
              {backTitle || label}
            </div>
            {backDescription && (
              <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 2, lineHeight: 1.3 }}>
                {backDescription}
              </div>
            )}
          </div>

          {backDetails && backDetails.length > 0 && (
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              {backDetails.map((item, idx) => (
                <div
                  key={idx}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "baseline",
                    gap: 8,
                    fontSize: 11.5,
                    lineHeight: 1.3,
                  }}
                >
                  <span style={{ color: "var(--text-muted)", minWidth: 0 }}>{item.label}:</span>
                  <strong style={{ color: item.color || "var(--text)", whiteSpace: "nowrap", flexShrink: 0 }}>
                    {item.value}
                  </strong>
                </div>
              ))}
            </div>
          )}

          {backFormula && (
            <div className="kpi-formula-box">
              <strong>Fórmula:</strong> <code>{backFormula}</code>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
