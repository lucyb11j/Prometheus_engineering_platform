import React, { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import { AppIcons, DesignTokens, ThemeColors } from "../../theme";
import { AlertNotificationOut } from "../../types/api";
import { DataTable } from "../ui/DataTable";
import { Modal } from "../ui/Modal";
import { RoleGuard } from "../ui/RoleGuard";
import { StatusBadge } from "../ui/StatusBadge";

interface AlertsCenterModalProps {
  open: boolean;
  onClose: () => void;
  onCountChange?: (count: number) => void;
}

export const AlertsCenterModal: React.FC<AlertsCenterModalProps> = ({ open, onClose, onCountChange }) => {
  const [alerts, setAlerts] = useState<AlertNotificationOut[]>([]);
  const [evaluating, setEvaluating] = useState(false);
  const [info, setInfo] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadAlerts = useCallback(() => {
    apiRequest<AlertNotificationOut[]>("/alerts?limit=40")
      .then((res) => {
        setAlerts(res);
        onCountChange?.(res.length);
      })
      .catch((e) => setErr(e.message));
  }, [onCountChange]);

  useEffect(() => {
    if (open) loadAlerts();
  }, [open, loadAlerts]);

  const handleEvaluate = async () => {
    setEvaluating(true);
    setErr(null);
    setInfo(null);
    try {
      const res = await apiRequest<{ dispatched_count: number }>("/alerts/evaluate", { method: "POST" });
      setInfo(`Evaluación completada: ${res.dispatched_count} alertas registradas/despachadas.`);
      loadAlerts();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Error evaluando alertas");
    } finally {
      setEvaluating(false);
    }
  };

  const RefreshIcon = AppIcons.actions.refresh;

  return (
    <Modal
      open={open}
      title="Centro de Alertas Push & Webhooks (FR-060)"
      subtitle="Monitoreo de transgresiones EVM (SPI/CPI < 0.85) y alertas SCADA críticas"
      maxWidth={820}
      onClose={onClose}
      footer={
        <>
          <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
            Total en bitácora: <strong>{alerts.length}</strong>
          </span>
          <RoleGuard permission="etl:run">
            <button type="button" className="btn btn-primary" disabled={evaluating} onClick={handleEvaluate}>
              <RefreshIcon size={14} /> {evaluating ? "Evaluando umbrales..." : "Evaluar Umbrales Ahora"}
            </button>
          </RoleGuard>
        </>
      }
    >
      <div style={{ display: "grid", gap: DesignTokens.spacing.md }}>
        {info && (
          <div style={{ padding: 10, borderRadius: 8, background: ThemeColors.status.success.bg, color: ThemeColors.status.success.text, fontSize: 12 }}>
            {info}
          </div>
        )}
        {err && (
          <div style={{ padding: 10, borderRadius: 8, background: ThemeColors.status.danger.bg, color: ThemeColors.status.danger.text, fontSize: 12 }}>
            {err}
          </div>
        )}
        <DataTable
          rows={alerts}
          columns={[
            { key: "cat", header: "Categoría", render: (a) => <strong>{a.category}</strong> },
            { key: "ent", header: "Entidad", render: (a) => a.entity_id },
            { key: "tit", header: "Alerta", render: (a) => a.title },
            { key: "sev", header: "Severidad", render: (a) => <StatusBadge value={a.severity} /> },
            { key: "ch", header: "Canal", render: (a) => `${a.channel} (${a.delivery_status})` },
            { key: "dt", header: "Fecha", render: (a) => new Date(a.created_at).toLocaleString() },
          ]}
          keyExtractor={(a) => a.notification_id}
          maxRows={10}
          emptyText="Sin alertas activas registradas. Pulsa 'Evaluar Umbrales Ahora' para auditar el portafolio."
        />
      </div>
    </Modal>
  );
};
