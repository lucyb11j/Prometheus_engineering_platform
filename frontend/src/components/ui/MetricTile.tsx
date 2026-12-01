import React from "react";
import { DesignTokens, ThemeColors } from "../../theme";

interface MetricTileProps {
  label: string;
  value: React.ReactNode;
  valueColor?: string;
}

export const MetricTile: React.FC<MetricTileProps> = ({ label, value, valueColor }) => (
  <div
    style={{
      padding: DesignTokens.spacing.sm + 2,
      background: ThemeColors.surface.muted,
      borderRadius: DesignTokens.radius.md,
      border: `1px solid ${ThemeColors.border.default}`,
    }}
  >
    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{label}</div>
    <div style={{ fontSize: 15, fontWeight: 700, color: valueColor || ThemeColors.text.primary, marginTop: 2 }}>
      {value}
    </div>
  </div>
);
