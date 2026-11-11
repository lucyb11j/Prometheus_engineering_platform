import React from "react";

const SUCCESS_STATES = new Set([
  "ON TRACK",
  "ONLINE",
  "PASS",
  "SUCCESS",
  "ACTIVE",
  "LOW",
  "ON SCHEDULE",
  "WITHIN BUDGET",
  "HEALTHY",
]);
const WARNING_STATES = new Set(["AT RISK", "RUNNING", "MEDIUM", "REGISTERED", "MODERATE DELAY", "DEGRADED"]);
const DANGER_STATES = new Set([
  "CRITICAL",
  "HIGH",
  "ERROR",
  "FAIL",
  "FAILED",
  "DISABLED",
  "CRITICAL DELAY",
  "OVERRUN RISK",
]);

export const StatusBadge: React.FC<{ value: string | null | undefined }> = ({ value }) => {
  const text = (value || "N/A").toString();
  const normalized = text.toUpperCase();

  let cls = "badge-neutral";
  if (SUCCESS_STATES.has(normalized)) cls = "badge-success";
  else if (WARNING_STATES.has(normalized)) cls = "badge-warning";
  else if (DANGER_STATES.has(normalized)) cls = "badge-danger";

  return <span className={`badge ${cls}`}>{text}</span>;
};

