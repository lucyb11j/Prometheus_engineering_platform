import React, { Suspense, lazy, useMemo, useState } from "react";
import { Activity, BarChart3, Cpu, Database, LayoutDashboard, LogOut, ShieldCheck, TrendingUp, Users, Wrench } from "lucide-react";
import { hasPermission, NAV_ITEMS, PageId } from "./config/rbac";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LoginPage } from "./pages/LoginPage";

const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const OperationsPage = lazy(() => import("./pages/OperationsPage"));
const AssetsWorkforcePage = lazy(() => import("./pages/AssetsWorkforcePage"));
const ForecastingPage = lazy(() => import("./pages/ForecastingPage"));
const AdvancedAnalyticsPage = lazy(() => import("./pages/AdvancedAnalyticsPage"));
const DigitalTwinPage = lazy(() => import("./pages/DigitalTwinPage"));
const SourcesEtlPage = lazy(() => import("./pages/SourcesEtlPage"));
const UsersPage = lazy(() => import("./pages/UsersPage"));

const PAGE_ICONS: Record<PageId, React.ReactNode> = {
  dashboard: <LayoutDashboard size={17} />,
  operations: <BarChart3 size={17} />,
  assets: <Wrench size={17} />,
  forecasting: <TrendingUp size={17} />,
  advanced: <Cpu size={17} />,
  "digital-twin": <Activity size={17} />,
  "sources-etl": <Database size={17} />,
  users: <Users size={17} />,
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
  const [activePage, setActivePage] = useState<PageId>("dashboard");

  const visibleNavItems = useMemo(
    () => NAV_ITEMS.filter((item) => hasPermission(user?.role, item.permission)),
    [user?.role]
  );

  if (loading) {
    return <div style={{ padding: 40, textAlign: "center" }}>Cargando sesión...</div>;
  }

  if (!user) {
    return <LoginPage />;
  }

  const currentItem = visibleNavItems.find((i) => i.id === activePage) || visibleNavItems[0];
  const ActiveComponent = currentItem ? PAGE_COMPONENTS[currentItem.id] : DashboardPage;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <ShieldCheck size={20} color="#60a5fa" />
          <span>Prometheus PAP</span>
        </div>

        <nav className="nav-list">
          {visibleNavItems.map((item) => (
            <button
              key={item.id}
              className={`nav-btn ${currentItem?.id === item.id ? "active" : ""}`}
              onClick={() => setActivePage(item.id)}
            >
              {PAGE_ICONS[item.id]}
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div style={{ borderTop: "1px solid rgba(255,255,255,0.1)", paddingTop: 14, fontSize: 12 }}>
          <div style={{ color: "#fff", fontWeight: 600 }}>{user.full_name}</div>
          <div style={{ color: "#94a3b8", marginBottom: 10 }}>
            {user.username} · <strong>{user.role}</strong>
          </div>
          <button className="btn" style={{ width: "100%", justifyContent: "center" }} onClick={logout}>
            <LogOut size={14} /> Cerrar sesión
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
          <Suspense fallback={<div style={{ padding: 24 }}>Cargando módulo...</div>}>
            <ActiveComponent />
          </Suspense>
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
