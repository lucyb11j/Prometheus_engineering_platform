import React, { Suspense, lazy, useMemo, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";
import { ProjectDetailView } from "./components/projects/ProjectDetailView";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { LoadingState } from "./components/ui/LoadingState";
import { hasPermission, NAV_ITEMS, PageId } from "./config/rbac";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LoginPage } from "./pages/LoginPage";
import { AppIcons, DesignTokens, ThemeColors } from "./theme";

const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const OperationsPage = lazy(() => import("./pages/OperationsPage"));
const AssetsWorkforcePage = lazy(() => import("./pages/AssetsWorkforcePage"));
const ForecastingPage = lazy(() => import("./pages/ForecastingPage"));
const AdvancedAnalyticsPage = lazy(() => import("./pages/AdvancedAnalyticsPage"));
const DigitalTwinPage = lazy(() => import("./pages/DigitalTwinPage"));
const SourcesEtlPage = lazy(() => import("./pages/SourcesEtlPage"));
const UsersPage = lazy(() => import("./pages/UsersPage"));

const PAGE_ICONS: Record<PageId, React.ReactNode> = {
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
  const [drawerOpen, setDrawerOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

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

        <div style={{ borderTop: `1px solid ${ThemeColors.border.subtle}`, paddingTop: 14, fontSize: 12 }}>
          <div style={{ color: ThemeColors.text.inverse, fontWeight: 600 }}>{user.full_name}</div>
          <div style={{ color: ThemeColors.text.subtle, marginBottom: 10 }}>
            {user.username} · <strong>{user.role}</strong>
          </div>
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
          <span className="badge badge-neutral">Rol: {user.role}</span>
        </header>

        <main className="content">
          <ErrorBoundary>
            <Suspense fallback={<LoadingState label={`Cargando ${currentItem?.label || "módulo"}...`} />}>
              <Routes>
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/projects/:projectId" element={<ProjectDeepLinkRoute />} />
                <Route path="/operations" element={<OperationsPage />} />
                <Route path="/assets" element={<AssetsWorkforcePage />} />
                <Route path="/forecasting" element={<ForecastingPage />} />
                <Route path="/advanced" element={<AdvancedAnalyticsPage />} />
                <Route path="/digital-twin" element={<DigitalTwinPage />} />
                <Route path="/sources-etl" element={<SourcesEtlPage />} />
                <Route path="/users" element={<UsersPage />} />
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            </Suspense>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
};

export const App: React.FC = () => (
  <BrowserRouter>
    <AuthProvider>
      <AuthenticatedApp />
    </AuthProvider>
  </BrowserRouter>
);

export default App;
