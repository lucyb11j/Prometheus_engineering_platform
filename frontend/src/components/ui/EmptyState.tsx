import React from "react";
import { AppIcons, DesignTokens, ThemeColors } from "../../theme";

interface EmptyStateProps {
  title?: string;
  description?: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title = "Sin registros disponibles",
  description = "No se encontraron datos para los filtros seleccionados.",
  action,
}) => {
  const InfoIcon = AppIcons.status.info;
  return (
    <div
      role="status"
      style={{
        padding: DesignTokens.spacing["2xl"],
        textAlign: "center",
        background: ThemeColors.surface.muted,
        borderRadius: DesignTokens.radius.lg,
        border: `1px dashed ${ThemeColors.border.default}`,
        color: ThemeColors.text.muted,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: DesignTokens.spacing.sm,
      }}
    >
      <InfoIcon size={24} color={ThemeColors.text.subtle} />
      <div style={{ fontSize: DesignTokens.typography.fontSizes.md, fontWeight: DesignTokens.typography.fontWeights.semibold, color: ThemeColors.text.primary }}>
        {title}
      </div>
      <div style={{ fontSize: DesignTokens.typography.fontSizes.sm, maxWidth: 380 }}>
        {description}
      </div>
      {action && <div style={{ marginTop: DesignTokens.spacing.xs }}>{action}</div>}
    </div>
  );
};
