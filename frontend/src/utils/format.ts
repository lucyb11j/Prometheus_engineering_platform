export function formatUsd(val: number | string | null | undefined): string {
  const num = Number(val ?? 0);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(Number.isFinite(num) ? num : 0);
}

