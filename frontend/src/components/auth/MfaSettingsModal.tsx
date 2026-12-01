import React, { useState } from "react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { DesignTokens, ThemeColors } from "../../theme";
import { MfaSetupOut } from "../../types/api";
import { Modal } from "../ui/Modal";
import { StatusBadge } from "../ui/StatusBadge";

interface MfaSettingsModalProps {
  open: boolean;
  onClose: () => void;
}

export const MfaSettingsModal: React.FC<MfaSettingsModalProps> = ({ open, onClose }) => {
  const { user, refreshProfile } = useAuth();
  const [setupData, setSetupData] = useState<MfaSetupOut | null>(null);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const isEnabled = Boolean(user?.mfa_enabled);

  const handleInitSetup = async () => {
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const res = await apiRequest<MfaSetupOut>("/auth/mfa/setup", { method: "POST" });
      setSetupData(res);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Error iniciando MFA");
    } finally {
      setBusy(false);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      await apiRequest("/auth/mfa/verify", { method: "POST", body: JSON.stringify({ code }) });
      await refreshProfile();
      setSetupData(null);
      setCode("");
      setMsg("MFA TOTP activado correctamente para tu cuenta.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Código TOTP inválido");
    } finally {
      setBusy(false);
    }
  };

  const handleDisable = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      await apiRequest("/auth/mfa/disable", { method: "POST", body: JSON.stringify({ code }) });
      await refreshProfile();
      setCode("");
      setMsg("MFA TOTP desactivado.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Código TOTP inválido");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      title="Seguridad de Cuenta — MFA TOTP (RFC 6238)"
      subtitle={`Usuario: ${user?.username || "-"} · Rol: ${user?.role || "-"}`}
      maxWidth={500}
      onClose={onClose}
    >
      <div style={{ display: "grid", gap: DesignTokens.spacing.md }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: DesignTokens.spacing.md, background: ThemeColors.surface.muted, borderRadius: DesignTokens.radius.md }}>
          <span style={{ fontSize: 13, fontWeight: 600 }}>Estado actual de verificación en 2 pasos:</span>
          <StatusBadge value={isEnabled ? "ONLINE" : "INACTIVE"} />
        </div>

        {msg && <div style={{ padding: 10, borderRadius: 8, background: ThemeColors.status.success.bg, color: ThemeColors.status.success.text, fontSize: 12 }}>{msg}</div>}
        {err && <div style={{ padding: 10, borderRadius: 8, background: ThemeColors.status.danger.bg, color: ThemeColors.status.danger.text, fontSize: 12 }}>{err}</div>}

        {!isEnabled && !setupData && (
          <div style={{ display: "grid", gap: 10 }}>
            <p style={{ margin: 0, fontSize: 12, color: "var(--text-muted)" }}>
              Protege tu cuenta con un autenticador TOTP (Google Authenticator, Authy o Microsoft Authenticator).
            </p>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={handleInitSetup}>
              {busy ? "Generando secreto..." : "Generar Secreto TOTP"}
            </button>
          </div>
        )}

        {!isEnabled && setupData && (
          <form onSubmit={handleVerify} style={{ display: "grid", gap: 10 }}>
            <div style={{ padding: 10, borderRadius: 8, background: ThemeColors.surface.muted, border: `1px solid ${ThemeColors.border.default}`, fontSize: 12 }}>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>1. Registra esta clave secreta Base32 en tu app autenticadora:</div>
              <code style={{ fontSize: 14, fontWeight: 700, color: ThemeColors.brand.primary, wordBreak: "break-all" }}>{setupData.secret}</code>
              <div style={{ marginTop: 6, fontSize: 11, color: "var(--text-muted)", wordBreak: "break-all" }}>
                URI: <code>{setupData.otpauth_uri}</code>
              </div>
            </div>
            <div>
              <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                2. Ingresa el código de 6 dígitos generado para confirmar:
              </label>
              <input
                className="input"
                inputMode="numeric"
                maxLength={6}
                placeholder="123456"
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                required
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={busy || code.length !== 6}>
              {busy ? "Verificando..." : "Activar MFA TOTP"}
            </button>
          </form>
        )}

        {isEnabled && (
          <form onSubmit={handleDisable} style={{ display: "grid", gap: 10 }}>
            <p style={{ margin: 0, fontSize: 12, color: "var(--text-muted)" }}>
              Para desactivar MFA TOTP ingresa un código vigente de tu aplicación autenticadora:
            </p>
            <input
              className="input"
              inputMode="numeric"
              maxLength={6}
              placeholder="Código actual de 6 dígitos"
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              required
            />
            <button type="submit" className="btn" disabled={busy || code.length !== 6}>
              {busy ? "Desactivando..." : "Desactivar MFA"}
            </button>
          </form>
        )}
      </div>
    </Modal>
  );
};
