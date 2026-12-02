import { describe, expect, it } from "vitest";
import { AppIcons, DesignTokens, ThemeColors, getCpiColor, getSpiColor } from "../../theme";
import { formatCompactUsd, formatModelMetrics, formatUsd } from "../format";
import { enqueueOfflineMutation, flushOfflineMutations, listOfflineMutations } from "../offlineQueue";

describe("Format utilities", () => {
  it("formats USD currency without decimals", () => {
    expect(formatUsd(1250000)).toBe("$1,250,000");
    expect(formatUsd(null)).toBe("$0");
  });

  it("formats compact USD values cleanly", () => {
    expect(formatCompactUsd(2_450_000)).toBe("$2.5M");
    expect(formatCompactUsd(-45_000)).toBe("-$45k");
    expect(formatCompactUsd(350)).toBe("$350");
  });

  it("formats ML out-of-sample metrics including RMSE, MAPE, F1 and ROC-AUC", () => {
    const out = formatModelMetrics({ rmse_pct: 4.12, mape_pct: 6.5, f1_score: 0.85, roc_auc: 0.912 });
    expect(out).toContain("RMSE 4.12%");
    expect(out).toContain("MAPE 6.5%");
    expect(out).toContain("F1 85.0%");
    expect(out).toContain("ROC-AUC 0.912");
  });
});

describe("Centralized Design System (ThemeColors, DesignTokens, AppIcons)", () => {
  it("maps SPI and CPI thresholds consistently to semantic status colors", () => {
    expect(getSpiColor(0.98)).toBe(ThemeColors.status.success.main);
    expect(getSpiColor(0.90)).toBe(ThemeColors.status.warning.main);
    expect(getSpiColor(0.75)).toBe(ThemeColors.status.danger.main);
    expect(getCpiColor(1.02)).toBe(ThemeColors.status.success.main);
    expect(getCpiColor(0.80)).toBe(ThemeColors.status.danger.main);
  });

  it("exposes DesignTokens and AppIcons single sources of truth", () => {
    expect(DesignTokens.radius.md).toBe("8px");
    expect(DesignTokens.layout.sidebarWidth).toBe("256px");
    expect(AppIcons.nav.dashboard).toBeDefined();
    expect(AppIcons.nav.menu).toBeDefined();
    expect(AppIcons.actions.expand).toBeDefined();
  });
});

describe("Offline Mutation Queue (PWA Fase 3)", () => {
  it("enqueues and flushes pending mutations FIFO when online", async () => {
    await enqueueOfflineMutation({ path: "/digital-twin/telemetry", method: "POST", body: '{"reading_value":80}' });
    const queued = await listOfflineMutations();
    expect(queued.length).toBeGreaterThanOrEqual(1);

    const sent: string[] = [];
    const res = await flushOfflineMutations(async (path) => {
      sent.push(path);
    });
    expect(res.synced).toBeGreaterThanOrEqual(1);
    expect(res.remaining).toBe(0);
    expect(sent).toContain("/digital-twin/telemetry");
  });
});
