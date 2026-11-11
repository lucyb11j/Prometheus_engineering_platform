import React from "react";

interface ProgressBarProps {
  value: number;
  suffix?: string;
}

export const ProgressBar: React.FC<ProgressBarProps> = ({ value, suffix = "%" }) => {
  const clamped = Math.min(100, Math.max(0, Number(value || 0)));
  return (
    <div style={{ display: "inline-flex", alignItems: "center" }}>
      <span className="progress-track">
        <span className="progress-fill" style={{ width: `${clamped}%`, display: "block" }} />
      </span>
      <span style={{ fontVariantNumeric: "tabular-nums" }}>
        {clamped.toFixed(1)}{suffix}
      </span>
    </div>
  );
};

