/**
 * Centralized Color System — Prometheus Analytics Platform
 * Single Source of Truth (SSOT) para CSS (:root), UI React y Recharts
 * Conforme con ISO/IEC 25010 y WCAG 2.1 AA
 */

export type ThemeMode = "light" | "dark";

export const ThemeColors = {
  brand: {
    primary: "#1d4ed8",       // Cobalt Blue (Acción Principal / Costo Real)
    primaryHover: "#1e40af",  // Cobalt Darker
    primaryMuted: "#2563eb",  // Electric Blue (Info / Enlaces)
    navy: "#0f172a",          // Industrial Navy (Sidebar & Títulos)
    teal: "#0d9488",          // Industrial Teal (SCADA / Gemelo Digital)
    purple: "#7c3aed",        // Predictive Purple (ML / EAC)
    sky: "#0284c7",           // Sky Blue (Métricas secundarias)
  },

  surface: {
    bg: "#f1f5f9",            // Canvas background (Slate-100)
    canvas: "#ffffff",        // Card & Modal surface
    muted: "#f8fafc",         // Subtle elevated surface (Slate-50)
    sidebar: "#0f172a",       // Sidebar background
    cardHover: "#f8fafc",     // Table / Card hover
  },

  border: {
    default: "#e2e8f0",       // Slate-200
    subtle: "rgba(255, 255, 255, 0.10)",
    focus: "#1d4ed8",
  },

  text: {
    primary: "#0f172a",       // Slate-900 (Contraste > 15:1 sobre blanco)
    muted: "#475569",         // Slate-600 (WCAG AA >= 7:1 sobre blanco)
    subtle: "#94a3b8",        // Slate-400
    inverse: "#ffffff",
    sidebar: "#cbd5e1",
  },

  status: {
    success: {
      main: "#16a34a",
      bg: "#dcfce7",
      text: "#166534",
      border: "#86efac",
    },
    warning: {
      main: "#ea580c",
      amber: "#d97706",
      yellow: "#ca8a04",      // Contraste WCAG AA mejorado frente a #eab308
      bg: "#fef3c7",
      text: "#92400e",
      border: "#fde68a",
    },
    danger: {
      main: "#dc2626",
      bg: "#fee2e2",
      text: "#991b1b",
      border: "#fca5a5",
    },
    info: {
      main: "#2563eb",
      bg: "#dbeafe",
      text: "#1e40af",
      border: "#93c5fd",
    },
    neutral: {
      main: "#64748b",
      bg: "#e2e8f0",
      text: "#334155",
      border: "#cbd5e1",
    },
  },

  /**
   * Semántica 1-a-1 unificada para TODOS los gráficos de la plataforma:
   * - budget / planned (Línea Base PV/BAC) -> Slate-500 (#64748b) [contraste AA en leyendas]
   * - actual / actualAlt (Costo Real AC)   -> Cobalt Blue (#1d4ed8) [unificado en todos los módulos]
   * - earnedValue (Valor Ganado EV)        -> Emerald (#16a34a)
   * - forecast (Proyección ML / EAC)       -> Purple (#7c3aed)
   */
  charts: {
    budget: "#64748b",        // Línea Base / Presupuesto (Slate-500, legible WCAG AA)
    planned: "#64748b",       // Planificado PV (Slate-500)
    actual: "#1d4ed8",        // Costo Real AC (Cobalt Blue unificado)
    actualAlt: "#1d4ed8",     // Mismo color semántico para Costo Real en toda la app
    earnedValue: "#16a34a",   // Valor Ganado EV (Emerald)
    forecast: "#7c3aed",      // Pronóstico ML / EAC (Purple)
    grid: "#e2e8f0",
    tooltipBg: "#ffffff",
    series: [
      "#1d4ed8",
      "#0d9488",
      "#7c3aed",
      "#ea580c",
      "#16a34a",
      "#0284c7",
      "#d97706",
      "#dc2626",
    ],
  },
} as const;

export const ThemeCssVariables: Record<ThemeMode, Record<string, string>> = {
  light: {
    "--bg": ThemeColors.surface.bg,
    "--surface": ThemeColors.surface.canvas,
    "--surface-muted": ThemeColors.surface.muted,
    "--border": ThemeColors.border.default,
    "--text": ThemeColors.text.primary,
    "--text-muted": ThemeColors.text.muted,
    "--primary": ThemeColors.brand.primary,
    "--primary-hover": ThemeColors.brand.primaryHover,
    "--primary-muted": ThemeColors.brand.primaryMuted,
    "--sidebar-bg": ThemeColors.surface.sidebar,
    "--sidebar-text": ThemeColors.text.sidebar,
    "--success": ThemeColors.status.success.main,
    "--success-bg": ThemeColors.status.success.bg,
    "--success-text": ThemeColors.status.success.text,
    "--warning": ThemeColors.status.warning.main,
    "--warning-amber": ThemeColors.status.warning.amber,
    "--warning-bg": ThemeColors.status.warning.bg,
    "--warning-text": ThemeColors.status.warning.text,
    "--danger": ThemeColors.status.danger.main,
    "--danger-bg": ThemeColors.status.danger.bg,
    "--danger-text": ThemeColors.status.danger.text,
    "--neutral-bg": ThemeColors.status.neutral.bg,
    "--neutral-text": ThemeColors.status.neutral.text,
    "--info": ThemeColors.status.info.main,
    "--teal": ThemeColors.brand.teal,
    "--purple": ThemeColors.brand.purple,
    "--table-hover": ThemeColors.surface.cardHover,
    "--flip-back-bg": ThemeColors.surface.muted,
    "--flip-back-border": ThemeColors.brand.navy,
  },
  dark: {
    "--bg": "#0b1120",
    "--surface": "#111c33",
    "--surface-muted": "#162340",
    "--border": "#243454",
    "--text": "#f1f5f9",
    "--text-muted": "#94a3b8",
    "--primary": "#3b82f6",
    "--primary-hover": "#2563eb",
    "--primary-muted": "#60a5fa",
    "--sidebar-bg": "#070c18",
    "--sidebar-text": "#cbd5e1",
    "--success": "#22c55e",
    "--success-bg": "rgba(34, 197, 94, 0.16)",
    "--success-text": "#86efac",
    "--warning": "#f97316",
    "--warning-amber": "#f59e0b",
    "--warning-bg": "rgba(245, 158, 11, 0.16)",
    "--warning-text": "#fcd34d",
    "--danger": "#ef4444",
    "--danger-bg": "rgba(239, 68, 68, 0.18)",
    "--danger-text": "#fca5a5",
    "--neutral-bg": "#1e293b",
    "--neutral-text": "#cbd5e1",
    "--info": "#60a5fa",
    "--teal": "#14b8a6",
    "--purple": "#a78bfa",
    "--table-hover": "#1a2947",
    "--flip-back-bg": "#162340",
    "--flip-back-border": "#3b82f6",
  },
};

export function applyThemeToDom(mode: ThemeMode): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.setAttribute("data-theme", mode);
  const vars = ThemeCssVariables[mode];
  for (const [key, val] of Object.entries(vars)) {
    root.style.setProperty(key, val);
  }
}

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

export function getMaintenanceTypeColor(type: string | null | undefined): string {
  const t = (type || "").toLowerCase();
  if (t.includes("emerg")) return ThemeColors.status.danger.main;
  if (t.includes("correct")) return ThemeColors.status.warning.main;
  if (t.includes("predict")) return ThemeColors.brand.purple;
  if (t.includes("prevent")) return ThemeColors.status.success.main;
  return ThemeColors.brand.teal;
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
