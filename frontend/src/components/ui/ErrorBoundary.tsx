import React from "react";
import { AppIcons, ThemeColors } from "../../theme";

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, ErrorBoundaryState> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, message: error?.message || "Error inesperado al renderizar el módulo." };
  }

  render() {
    if (this.state.hasError) {
      const WarningIcon = AppIcons.status.warning;
      const RefreshIcon = AppIcons.actions.refresh;
      return (
        <div
          className="card"
          style={{
            borderLeft: `4px solid ${ThemeColors.status.danger.main}`,
            padding: 24,
            maxWidth: 640,
            margin: "24px auto",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
            <WarningIcon size={20} color={ThemeColors.status.danger.main} />
            <h3 style={{ margin: 0, fontSize: 16 }}>Error al cargar el módulo</h3>
          </div>
          <p style={{ margin: "0 0 16px", fontSize: 13, color: "var(--text-muted)" }}>
            {this.state.message}
          </p>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => this.setState({ hasError: false, message: "" })}
          >
            <RefreshIcon size={14} /> Reintentar
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
