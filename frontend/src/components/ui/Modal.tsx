import React, { useEffect } from "react";
import { AppIcons, DesignTokens } from "../../theme";

interface ModalProps {
  open: boolean;
  title: string;
  subtitle?: string;
  maxWidth?: number;
  onClose: () => void;
  children: React.ReactNode;
  footer?: React.ReactNode;
}

export const Modal: React.FC<ModalProps> = ({
  open,
  title,
  subtitle,
  maxWidth = 540,
  onClose,
  children,
  footer,
}) => {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const CloseIcon = AppIcons.actions.close;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={title} onClick={onClose}>
      <div
        className="card modal-panel"
        style={{
          maxWidth,
          borderRadius: DesignTokens.radius.xl,
          boxShadow: DesignTokens.shadows.modal,
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            marginBottom: DesignTokens.spacing.md,
            gap: DesignTokens.spacing.md,
          }}
        >
          <div>
            <h3 style={{ margin: 0, fontSize: 17 }}>{title}</h3>
            {subtitle && (
              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{subtitle}</span>
            )}
          </div>
          <button
            type="button"
            className="btn"
            aria-label="Cerrar modal"
            style={{ padding: "4px 8px" }}
            onClick={onClose}
          >
            <CloseIcon size={15} />
          </button>
        </div>

        <div>{children}</div>

        {footer && (
          <div
            style={{
              marginTop: DesignTokens.spacing.lg,
              paddingTop: DesignTokens.spacing.md,
              borderTop: "1px solid var(--border)",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: DesignTokens.spacing.sm,
            }}
          >
            {footer}
          </div>
        )}
      </div>
    </div>
  );
};
