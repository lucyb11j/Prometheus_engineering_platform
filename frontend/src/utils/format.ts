export function formatUsd(val: number | string | null | undefined): string {
  const num = Number(val ?? 0);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(Number.isFinite(num) ? num : 0);
}

export function formatCompactUsd(val: number | string | null | undefined): string {
  const v = Number(val ?? 0);
  if (!Number.isFinite(v)) return "$0";
  const abs = Math.abs(v);
  const sign = v < 0 ? "-" : "";
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(1)}M`;
  if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(0)}k`;
  return `${sign}$${Math.round(abs)}`;
}

const METRIC_LABELS: Record<string, (v: number) => string> = {
  r2_score: (v) => `R² ${(v * 100).toFixed(1)}%`,
  mae_pct: (v) => `MAE ${v.toFixed(2)}%`,
  rmse_pct: (v) => `RMSE ${v.toFixed(2)}%`,
  mape_pct: (v) => `MAPE ${v.toFixed(1)}%`,
  accuracy: (v) => `Exactitud ${(v * 100).toFixed(1)}%`,
  f1_score: (v) => `F1 ${(v * 100).toFixed(1)}%`,
  roc_auc: (v) => `ROC-AUC ${v.toFixed(3)}`,
  positive_delay_rate: (v) => `Tasa retraso ${(v * 100).toFixed(0)}%`,
  anomaly_rate: (v) => `Anomalías ${(v * 100).toFixed(1)}%`,
  contamination: (v) => `Umbral ${(v * 100).toFixed(0)}%`,
};

export function formatModelMetrics(metrics: Record<string, number>): string {
  return Object.entries(metrics || {})
    .map(([k, v]) => (METRIC_LABELS[k] ? METRIC_LABELS[k](Number(v)) : `${k}: ${v}`))
    .join(" · ");
}
