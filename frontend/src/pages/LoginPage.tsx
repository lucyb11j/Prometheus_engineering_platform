import React, { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { ThemeColors } from "../theme";

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [showMfa, setShowMfa] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(username, password, showMfa ? mfaCode : undefined);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Error de autenticación";
      if (msg.toLowerCase().includes("mfa")) {
        setShowMfa(true);
      }
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: `linear-gradient(135deg, ${ThemeColors.brand.navy} 0%, ${ThemeColors.brand.primaryHover} 100%)`,
        padding: 20,
      }}
    >
      <form className="card" onSubmit={handleSubmit} style={{ width: "100%", maxWidth: 400 }}>
        <h2 style={{ margin: "0 0 4px", fontSize: 20 }}>Prometheus Analytics Platform</h2>
        <p style={{ margin: "0 0 20px", fontSize: 13, color: "var(--text-muted)" }}>
          Control Tower Corporativo — Acceso JWT &amp; MFA TOTP
        </p>

        {error && (
          <div
            style={{
              background: ThemeColors.status.danger.bg,
              color: ThemeColors.status.danger.text,
              padding: "8px 12px",
              borderRadius: 8,
              fontSize: 13,
              marginBottom: 14,
            }}
          >
            {error}
          </div>
        )}

        <div style={{ marginBottom: 12 }}>
          <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
            Usuario
          </label>
          <input
            className="input"
            placeholder="Ingrese su usuario"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
        </div>

        <div style={{ marginBottom: showMfa ? 12 : 14 }}>
          <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
            Contraseña
          </label>
          <input
            className="input"
            type="password"
            placeholder="••••••••"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>

        {showMfa ? (
          <div style={{ marginBottom: 16 }}>
            <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
              Código MFA TOTP (6 dígitos)
            </label>
            <input
              className="input"
              inputMode="numeric"
              pattern="[0-9]{6}"
              maxLength={6}
              placeholder="Ej. 482910"
              value={mfaCode}
              onChange={(e) => setMfaCode(e.target.value.replace(/\D/g, ""))}
              required
            />
          </div>
        ) : (
          <div style={{ marginBottom: 14, textAlign: "right" }}>
            <button
              type="button"
              onClick={() => setShowMfa(true)}
              style={{
                background: "none",
                border: "none",
                padding: 0,
                color: ThemeColors.brand.primary,
                fontSize: 12,
                cursor: "pointer",
              }}
            >
              ¿Tu cuenta tiene MFA TOTP? Ingresar código
            </button>
          </div>
        )}

        <button className="btn btn-primary" type="submit" disabled={submitting} style={{ width: "100%", justifyContent: "center" }}>
          {submitting ? "Validando..." : "Iniciar Sesión"}
        </button>

        {import.meta.env.DEV && (
          <p style={{ margin: "14px 0 0", fontSize: 11, color: "var(--text-muted)", textAlign: "center" }}>
            Entorno local: <code>superadmin</code> (SuperAdmin) · <code>admin</code> (Admin Org)
          </p>
        )}
      </form>
    </div>
  );
};
