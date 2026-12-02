import React, { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";
import { apiRequest } from "./api/client";
import { AlertsCenterModal } from "./components/alerts/AlertsCenterModal";
import { MfaSettingsModal } from "./components/auth/MfaSettingsModal";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { LoadingState } from "./components/ui/LoadingState";
import { hasPermission, NAV_ITEMS, PageId } from "./config/rbac";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LoginPage } from "./pages/LoginPage";
import { AppIcons, DesignTokens, ThemeColors, ThemeProvider, useTheme } from "./theme";
import { AlertNotificationOut } from "./types/api";
import { flushOfflineMutations, listOfflineMutations } from "./utils/offlineQueue";

const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const OperationsPage = lazy(() => import("./pages/OperationsPage"));
const AssetsWorkforcePage = lazy(() => import("./pages/AssetsWorkforcePage"));
const ForecastingPage = lazy(() => import("./pages/ForecastingPage"));
const AdvancedAnalyticsPage = lazy(() => import("./pages/AdvancedAnalyticsPage"));
const DigitalTwinPage = lazy(() => import("./pages/DigitalTwinPage"));
const SourcesEtlPage = lazy(() => import("./pages/SourcesEtlPage"));
const UsersPage = lazy(() => import("./pages/UsersPage"));
const SuperAdminPage = lazy(() => import("./pages/SuperAdminPage"));
const ProjectDetailView = lazy(() =>
  import("./components/projects/ProjectDetailView").then((m) => ({ default: m.ProjectDetailView }))
);

const PAGE_ICONS: Record<PageId, React.ReactNode> = {
  superadmin: <AppIcons.nav.brand size={17} />,
  dashboard: <AppIcons.nav.dashboard size={17} />,
  operations: <AppIcons.nav.operations size={17} />,
  assets: <AppIcons.nav.assets size={17} />,
  forecasting: <AppIcons.nav.forecasting size={17} />,
  advanced: <AppIcons.nav.advancedAnalytics size={17} />,
  "digital-twin": <AppIcons.nav.digitalTwin size={17} />,
  "sources-etl": <AppIcons.nav.sourcesEtl size={17} />,
  users: <AppIcons.nav.users size={17} />,
};

const ProjectDeepLinkRoute: React.FC = () => {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  if (!projectId) return <Navigate to="/dashboard" replace />;
  return <ProjectDetailView projectId={decodeURIComponent(projectId)} onBack={() => navigate("/dashboard")} />;
};

const AuthenticatedApp: React.FC = () => {
  const { user, loading, logout } = useAuth();
  const { mode, toggleMode } = useTheme();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [alertsOpen, setAlertsOpen] = useState(false);
  const [mfaOpen, setMfaOpen] = useState(false);
  const [alertCount, setAlertCount] = useState<number>(0);
  const [isOnline, setIsOnline] = useState<boolean>(() => (typeof navigator !== "undefined" ? navigator.onLine : true));
  const [pendingOfflineCount, setPendingOfflineCount] = useState<number>(0);
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    if (!user) return;
    apiRequest<AlertNotificationOut[]>("/alerts?limit=40")
      .then((res) => setAlertCount(res.length))
      .catch(() => {});
    listOfflineMutations()
      .then((q) => setPendingOfflineCount(q.length))
      .catch(() => {});
  }, [user]);

  useEffect(() => {
    const handleOnline = async () => {
      setIsOnline(true);
      const res = await flushOfflineMutations((p, init) => apiRequest(p, init));
      setPendingOfflineCount(res.remaining);
    };
    const handleOffline = () => setIsOnline(false);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  const visibleNavItems = useMemo(
    () => NAV_ITEMS.filter((item) => hasPermission(user?.role, item.permission)),
    [user?.role]
  );

  if (loading) {
    return (
      <div style={{ padding: DesignTokens.spacing["3xl"] }}>
        <LoadingState label="Validando sesión..." />
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  const activeSegment = location.pathname.replace(/^\//, "").split("/")[0] || "dashboard";
  const currentItem =
    visibleNavItems.find((i) => i.id === activeSegment) ||
    (activeSegment === "projects" ? visibleNavItems.find((i) => i.id === "dashboard") : visibleNavItems[0]);

  const BrandIcon = AppIcons.nav.brand;
  const MenuIcon = AppIcons.nav.menu;
  const CloseIcon = AppIcons.actions.close;
  const LogoutIcon = AppIcons.nav.logout;
  const AlertsIcon = AppIcons.actions.alerts;
  const MfaIcon = AppIcons.actions.mfa;
  const ThemeToggleIcon = mode === "light" ? AppIcons.actions.moon : AppIcons.actions.sun;

  const handleNav = (id: PageId) => {
    navigate(`/${id}`);
    setDrawerOpen(false);
  };

  return (
    <div className="app-shell">
      {drawerOpen && <div className="sidebar-backdrop" onClick={() => setDrawerOpen(false)} aria-hidden="true" />}

      <aside className={`sidebar${drawerOpen ? " is-open" : ""}`} aria-label="Navegación principal">
        <div className="sidebar-brand" style={{ justifyContent: "space-between" }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
            <BrandIcon size={20} color={ThemeColors.charts.budget} />
            <span>Prometheus PAP</span>
          </span>
          <button
            type="button"
            className="mobile-menu-btn"
            aria-label="Cerrar menú"
            onClick={() => setDrawerOpen(false)}
            style={{ color: ThemeColors.text.inverse }}
          >
            <CloseIcon size={18} />
          </button>
        </div>

        <nav className="nav-list">
          {visibleNavItems.map((item) => (
            <button
              key={item.id}
              className={`nav-btn ${currentItem?.id === item.id ? "active" : ""}`}
              onClick={() => handleNav(item.id)}
            >
              {PAGE_ICONS[item.id]}
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div style={{ borderTop: `1px solid ${ThemeColors.border.subtle}`, paddingTop: 14, fontSize: 12, display: "grid", gap: 8 }}>
          <div>
            <div style={{ color: ThemeColors.text.inverse, fontWeight: 600 }}>{user.full_name}</div>
            <div style={{ color: ThemeColors.text.subtle }}>
              {user.username} · <strong>{user.role}</strong>
            </div>
          </div>
          <button className="btn" style={{ width: "100%", justifyContent: "center" }} onClick={() => setMfaOpen(true)}>
            <MfaIcon size={14} /> Seguridad MFA ({user.mfa_enabled ? "ON" : "OFF"})
          </button>
          <button className="btn" style={{ width: "100%", justifyContent: "center" }} onClick={logout}>
            <LogoutIcon size={14} /> Cerrar sesión
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 13, color: "var(--text-muted)" }}>
            <button
              type="button"
              className="btn mobile-menu-btn"
              aria-label="Abrir menú de navegación"
              onClick={() => setDrawerOpen((v) => !v)}
            >
              <MenuIcon size={16} />
            </button>
            <span>
              Prometheus Analytics Platform · <strong>{currentItem?.label}</strong>
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            {(!isOnline || pendingOfflineCount > 0) && (
              <span className={`badge ${isOnline ? "badge-warning" : "badge-danger"}`}>
                {isOnline ? `Cola Offline: ${pendingOfflineCount}` : `Offline (${pendingOfflineCount} pendientes)`}
              </span>
            )}
            <button
              type="button"
              className="btn"
              style={{ padding: "5px 10px", fontSize: 12 }}
              onClick={toggleMode}
              title="Alternar tema Claro / Control Room Oscuro (Centralizador SSOT)"
            >
              <ThemeToggleIcon size={14} />
              <span>{mode === "light" ? "Oscuro" : "Claro"}</span>
            </button>
            <button
              type="button"
              className="btn"
              style={{ padding: "5px 10px", fontSize: 12 }}
              onClick={() => setAlertsOpen(true)}
              aria-label="Abrir centro de alertas"
            >
              <AlertsIcon size={14} color={alertCount > 0 ? ThemeColors.status.warning.main : undefined} />
              <span>Alertas ({alertCount})</span>
            </button>
            <span className="badge badge-neutral">Rol: {user.role}</span>
          </div>
        </header>

        <main className="content">
          <ErrorBoundary>
            <Suspense fallback={<LoadingState label={`Cargando ${currentItem?.label || "módulo"}...`} />}>
              <Routes>
                <Route
                  path="/superadmin"
                  element={hasPermission(user.role, "platform:superadmin") ? <SuperAdminPage /> : <Navigate to="/dashboard" replace />}
                />
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/projects/:projectId" element={<ProjectDeepLinkRoute />} />
                <Route path="/operations" element={<OperationsPage />} />
                <Route path="/assets" element={<AssetsWorkforcePage />} />
                <Route path="/forecasting" element={<ForecastingPage />} />
                <Route path="/advanced" element={<AdvancedAnalyticsPage />} />
                <Route path="/digital-twin" element={<DigitalTwinPage />} />
                <Route path="/sources-etl" element={<SourcesEtlPage />} />
                <Route
                  path="/users"
                  element={hasPermission(user.role, "users:manage") ? <UsersPage /> : <Navigate to="/dashboard" replace />}
                />
                <Route path="*" element={<Navigate to={user.role === "SuperAdmin" ? "/superadmin" : "/dashboard"} replace />} />
              </Routes>
            </Suspense>
          </ErrorBoundary>
        </main>
      </div>

      <AlertsCenterModal open={alertsOpen} onClose={() => setAlertsOpen(false)} onCountChange={setAlertCount} />
      <MfaSettingsModal open={mfaOpen} onClose={() => setMfaOpen(false)} />
    </div>
  );
};

export const App: React.FC = () => (
  <ThemeProvider>
    <BrowserRouter>
      <AuthProvider>
        <AuthenticatedApp />
      </AuthProvider>
    </BrowserRouter>
  </ThemeProvider>
);

export default App;
