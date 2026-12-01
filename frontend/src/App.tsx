import React, { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { LoadingState } from "./components/ui/LoadingState";
import { hasPermission, NAV_ITEMS, PageId } from "./config/rbac";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LoginPage } from "./pages/LoginPage";
import { AppIcons, ThemeColors } from "./theme";

const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const OperationsPage = lazy(() => import("./pages/OperationsPage"));
const AssetsWorkforcePage = lazy(() => import("./pages/AssetsWorkforcePage"));
const ForecastingPage = lazy(() => import("./pages/ForecastingPage"));
const AdvancedAnalyticsPage = lazy(() => import("./pages/AdvancedAnalyticsPage"));
const DigitalTwinPage = lazy(() => import("./pages/DigitalTwinPage"));
const SourcesEtlPage = lazy(() => import("./pages/SourcesEtlPage"));
const UsersPage = lazy(() => import("./pages/UsersPage"));

const VALID_PAGES = new Set<PageId>(NAV_ITEMS.map((i) => i.id));

function readPageFromHash(): PageId {
  const raw = window.location.hash.replace(/^#\/?/, "").trim() as PageId;
  return VALID_PAGES.has(raw) ? raw : "dashboard";
}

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

const PAGE_COMPONENTS: Record<PageId, React.LazyExoticComponent<React.FC>> = {
  dashboard: DashboardPage,
  operations: OperationsPage,
  assets: AssetsWorkforcePage,
  forecasting: ForecastingPage,
  advanced: AdvancedAnalyticsPage,
  "digital-twin": DigitalTwinPage,
  "sources-etl": SourcesEtlPage,
  users: UsersPage,
};

const AuthenticatedApp: React.FC = () => {
  const { user, loading, logout } = useAuth();
  const [activePage, setActivePage] = useState<PageId>(() => readPageFromHash());

  useEffect(() => {
    const onHashChange = () => setActivePage(readPageFromHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const navigateTo = (page: PageId) => {
    setActivePage(page);
    if (window.location.hash !== `#/${page}`) {
      window.location.hash = `#/${page}`;
    }
  };

  const visibleNavItems = useMemo(
    () => NAV_ITEMS.filter((item) => hasPermission(user?.role, item.permission)),
    [user?.role]
  );

  if (loading) {
    return <div style={{ padding: 40 }}><LoadingState label="Validando sesión..." /></div>;
  }

  if (!user) {
    return <LoginPage />;
  }

  const currentItem = visibleNavItems.find((i) => i.id === activePage) || visibleNavItems[0];
  const ActiveComponent = currentItem ? PAGE_COMPONENTS[currentItem.id] : DashboardPage;
  const LogoutIcon = AppIcons.nav.logout;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <ShieldCheck size={20} color={ThemeColors.charts.budget} />
          <span>Prometheus PAP</span>
        </div>

        <nav className="nav-list">
          {visibleNavItems.map((item) => (
            <button
              key={item.id}
              className={`nav-btn ${currentItem?.id === item.id ? "active" : ""}`}
              onClick={() => navigateTo(item.id)}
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
          <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
            Prometheus Analytics Platform · <strong>{currentItem?.label}</strong>
          </div>
          <span className="badge badge-neutral">Rol: {user.role}</span>
        </header>

        <main className="content">
          <ErrorBoundary>
            <Suspense fallback={<LoadingState label={`Cargando ${currentItem?.label || "módulo"}...`} />}>
              <ActiveComponent />
            </Suspense>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
};

export const App: React.FC = () => (
  <AuthProvider>
    <AuthenticatedApp />
  </AuthProvider>
);

export default App;
