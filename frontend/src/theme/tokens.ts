/**
 * Design Tokens — Prometheus Analytics Platform
 * Estandarización de espaciados, tipografías, bordes y dimensiones
 */

export const DesignTokens = {
  typography: {
    fontFamily: 'Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    fontFamilyMono: 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
    fontSizes: {
      xs: "11px",
      sm: "12px",
      base: "13px",
      md: "14px",
      lg: "16px",
      xl: "18px",
      "2xl": "22px",
      "3xl": "26px",
    },
    fontWeights: {
      regular: 400,
      medium: 500,
      semibold: 600,
      bold: 700,
    },
    letterSpacing: {
      tight: "-0.01em",
      normal: "0",
      wide: "0.03em",
      wider: "0.04em",
    },
  },

  spacing: {
    xs: "4px",
    sm: "8px",
    md: "12px",
    lg: "16px",
    xl: "20px",
    "2xl": "24px",
    "3xl": "32px",
  },

  radius: {
    sm: "4px",
    md: "8px",
    lg: "10px",
    xl: "14px",
    full: "9999px",
  },

  shadows: {
    card: "0 1px 3px rgba(15, 23, 42, 0.05)",
    dropdown: "0 4px 6px -1px rgba(15, 23, 42, 0.1), 0 2px 4px -2px rgba(15, 23, 42, 0.1)",
    modal: "0 20px 50px rgba(15, 23, 42, 0.25)",
  },

  layout: {
    sidebarWidth: "256px",
    contentMaxWidth: "1440px",
    headerHeight: "64px",
  },

  charts: {
    cartesianGrid: {
      strokeDasharray: "3 3",
      vertical: false,
    },
    barRadius: [5, 5, 0, 0] as [number, number, number, number],
    maxBarSize: 34,
    maxBarSizeGrouped: 22,
    barCategoryGap: "24%",
    barGap: 4,
    animationDuration: 400,
  },
} as const;
