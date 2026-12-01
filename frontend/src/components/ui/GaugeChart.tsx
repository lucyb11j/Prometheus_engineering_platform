import React from "react";
import { ThemeColors } from "../../theme";

interface GaugeChartProps {
  value: number;
  max?: number;
  label: string;
  subtitle?: string;
  unit?: string;
  thresholds?: { warn: number; danger: number; invert?: boolean };
  size?: number;
}

/**
 * Semicircular industrial Gauge SVG sin dependencias externas.
 * Soporta umbrales normales (mayor = mejor, ej. Disponibilidad/OEE)
 * o invertidos (mayor = peor, ej. Utilización Presupuestaria > 100%).
 */
export const GaugeChart: React.FC<GaugeChartProps> = ({
  value,
  max = 100,
  label,
  subtitle,
  unit = "%",
  thresholds = { warn: 85, danger: 70, invert: false },
  size = 160,
}) => {
  const safeVal = Number.isFinite(value) ? value : 0;
  const pct = Math.max(0, Math.min(1, safeVal / max));
  const r = 56;
  const cx = 80;
  const cy = 74;
  const circumference = Math.PI * r;
  const dashOffset = circumference * (1 - pct);

  let color: string = ThemeColors.status.success.main;
  if (thresholds.invert) {
    if (safeVal >= thresholds.danger) color = ThemeColors.status.danger.main;
    else if (safeVal >= thresholds.warn) color = ThemeColors.status.warning.main;
  } else {
    if (safeVal < thresholds.danger) color = ThemeColors.status.danger.main;
    else if (safeVal < thresholds.warn) color = ThemeColors.status.warning.main;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
      <svg width={size} height={size * 0.62} viewBox="0 0 160 100" role="img" aria-label={`${label}: ${safeVal}${unit}`}>
        <path
          d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
          fill="none"
          stroke={ThemeColors.charts.grid}
          strokeWidth={13}
          strokeLinecap="round"
        />
        <path
          d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
          fill="none"
          stroke={color}
          strokeWidth={13}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          style={{ transition: "stroke-dashoffset 0.45s ease" }}
        />
        <text
          x={cx}
          y={cy - 8}
          textAnchor="middle"
          fontSize="22"
          fontWeight="700"
          fill={ThemeColors.text.primary}
        >
          {safeVal.toFixed(1)}
          {unit}
        </text>
        <text x={cx} y={cy + 14} textAnchor="middle" fontSize="11" fontWeight="600" fill={ThemeColors.text.muted}>
          {label}
        </text>
      </svg>
      {subtitle && (
        <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: -2, textAlign: "center" }}>
          {subtitle}
        </div>
      )}
    </div>
  );
};
