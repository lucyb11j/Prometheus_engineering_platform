/**
 * Centralized Color System — Prometheus Analytics Platform
 * Single Source of Truth (SSOT) for UI, CSS, and Recharts
 * Conforme con ISO/IEC 25010 y WCAG 2.1 AA
 */

export const ThemeColors = {
  brand: {
    primary: "#1d4ed8",       // Electric Blue (Primary Action / Actual Cost)
    primaryHover: "#1e40af",  // Darker Blue on hover
    primaryMuted: "#2563eb",  // Cobalt Blue (Planned Cost / Info)
    navy: "#0f172a",          // Dark Navy (Sidebar & H1 Titles)
    teal: "#0f766e",          // Industrial Teal (SCADA & Digital Twin)
    purple: "#7c3aed",        // Predictive Purple (Machine Learning & AI)
    sky: "#0284c7",           // Sky Blue (Alternative metrics)
  },

  surface: {
    bg: "#f1f5f9",            // Canvas background (Slate-100)
    canvas: "#ffffff",        // Card & Modal surface (White)
    muted: "#f8fafc",         // Subtle elevated surface (Slate-50)
    sidebar: "#0f172a",       // Sidebar background
    cardHover: "#f8fafc",     // Table / Card hover
  },

  border: {
    default: "#e2e8f0",       // Subtle border (Slate-200)
    subtle: "rgba(255, 255, 255, 0.08)", // Sidebar border
    focus: "#1d4ed8",         // Focus state
  },

  text: {
    primary: "#0f172a",       // Primary high-contrast text (Slate-900)
    muted: "#64748b",         // Secondary / hint text (Slate-500)
    subtle: "#94a3b8",        // Disabled / watermark text (Slate-400)
    inverse: "#ffffff",       // Text on dark surfaces
    sidebar: "#cbd5e1",       // Sidebar text
  },

  status: {
    success: {
      main: "#16a34a",        // Green-600
      bg: "#dcfce7",          // Green-100
      text: "#166534",        // Green-800
      border: "#86efac",      // Green-300
    },
    warning: {
      main: "#ea580c",        // Orange-600
      amber: "#d97706",       // Amber-600
      yellow: "#eab308",      // Yellow-500
      bg: "#fef3c7",          // Amber-100
      text: "#92400e",        // Amber-800
      border: "#fde68a",      // Amber-200
    },
    danger: {
      main: "#dc2626",        // Red-600
      bg: "#fee2e2",          // Red-100
      text: "#991b1b",        // Red-800
      border: "#fca5a5",      // Red-300
    },
    info: {
      main: "#2563eb",        // Blue-600
      bg: "#dbeafe",          // Blue-100
      text: "#1e40af",        // Blue-800
      border: "#93c5fd",      // Blue-300
    },
    neutral: {
      main: "#64748b",        // Slate-500
      bg: "#e2e8f0",          // Slate-200
      text: "#334155",        // Slate-700
      border: "#cbd5e1",      // Slate-300
    },
  },

  charts: {
    budget: "#93c5fd",        // Light Blue (Baseline Budget)
    planned: "#2563eb",       // Cobalt Blue (Planned Cost / PV)
    actual: "#dc2626",        // Red (Actual Cost / AC)
    actualAlt: "#1d4ed8",     // Electric Blue (Alternative Actual Cost)
    earnedValue: "#16a34a",   // Emerald Green (Earned Value / EV)
    forecast: "#7c3aed",      // Predictive Purple (ML Projection)
    grid: "#e2e8f0",          // Cartesian grid lines
    tooltipBg: "#ffffff",
    series: [
      "#1d4ed8",              // Blue
      "#16a34a",              // Green
      "#ea580c",              // Orange
      "#7c3aed",              // Purple
      "#0f766e",              // Teal
      "#0284c7",              // Sky
      "#d97706",              // Amber
      "#dc2626",              // Red
    ],
  },
} as const;

/**
 * Helpers semánticos para cálculo dinámico de colores de estado industrial
 */

export const RISK_COLORS: Record<string, string> = {
  Critical: ThemeColors.status.danger.main,
  High: ThemeColors.status.warning.main,
  Medium: ThemeColors.status.warning.yellow,
  Low: ThemeColors.status.success.main,
};

export function getSpiColor(spi: number): string {
  if (spi >= 0.95) return ThemeColors.status.success.main;
  if (spi >= 0.85) return ThemeColors.status.warning.main;
  return ThemeColors.status.danger.main;
}

export function getCpiColor(cpi: number): string {
  if (cpi >= 1.0) return ThemeColors.status.success.main;
  if (cpi >= 0.9) return ThemeColors.status.warning.main;
  return ThemeColors.status.danger.main;
}

export function getRiskScoreColor(score: number): string {
  if (score >= 7.0) return ThemeColors.status.danger.main;
  if (score >= 4.0) return ThemeColors.status.warning.main;
  return ThemeColors.status.success.main;
}

export function getHealthTone(status: string | null | undefined): "success" | "warning" | "danger" | "primary" {
  if (!status) return "primary";
  const s = status.toUpperCase();
  if (s.includes("TRACK") || s.includes("ONLINE") || s.includes("PASS") || s.includes("SUCCESS") || s.includes("HEALTHY")) {
    return "success";
  }
  if (s.includes("RISK") || s.includes("WARN") || s.includes("MODERATE") || s.includes("DEGRADED")) {
    return "warning";
  }
  if (s.includes("CRITICAL") || s.includes("FAIL") || s.includes("HIGH") || s.includes("ERROR")) {
    return "danger";
  }
  return "primary";
}
