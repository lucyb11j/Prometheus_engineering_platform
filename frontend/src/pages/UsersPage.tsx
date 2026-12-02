import React, { useCallback, useEffect, useState } from "react";
import { UserPlus } from "lucide-react";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { Modal } from "../components/ui/Modal";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { DesignTokens, ThemeColors } from "../theme";
import { ProjectDashboardOut, Role, UserAuditOut, UserOut } from "../types/api";

export const UsersPage: React.FC = () => {
  const { user: currentUser } = useAuth();
  const isSuperAdmin = currentUser?.role === "SuperAdmin";

  const [users, setUsers] = useState<UserOut[]>([]);
  const [auditLogs, setAuditLogs] = useState<UserAuditOut[]>([]);
  const [projects, setProjects] = useState<ProjectDashboardOut[]>([]);
  const [search, setSearch] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("Analyst");
  const [organization, setOrganization] = useState(currentUser?.organization || "Prometheus Corporate");
  const [selectedRlsProjects, setSelectedRlsProjects] = useState<string[]>([]);
  const [editingUser, setEditingUser] = useState<UserOut | null>(null);
  const [editRlsProjects, setEditRlsProjects] = useState<string[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadUsers = useCallback(() => {
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    Promise.all([
      apiRequest<UserOut[]>(`/users${qs}`),
      apiRequest<UserAuditOut[]>("/users/audit?limit=15"),
      apiRequest<ProjectDashboardOut[]>("/analytics/projects"),
    ])
      .then(([u, a, p]) => {
        setUsers(u);
        setAuditLogs(a);
        setProjects(p);
      })
      .catch((err) => setError(err.message));
  }, [search]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const toggleProjectChip = (list: string[], id: string, setter: (next: string[]) => void) => {
    setter(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await apiRequest<UserOut>("/users", {
        method: "POST",
        body: JSON.stringify({
          username,
          email,
          full_name: fullName,
          password,
          role,
          organization: isSuperAdmin ? organization : currentUser?.organization,
          allowed_projects: selectedRlsProjects.length > 0 ? selectedRlsProjects : null,
        }),
      });
      setUsername("");
      setEmail("");
      setFullName("");
      setPassword("");
      setSelectedRlsProjects([]);
      setMessage("Usuario creado con alcance RBAC y Row-Level Security configurado.");
      loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error creando usuario");
    }
  };

  const handleSaveRls = async () => {
    if (!editingUser) return;
    setError(null);
    try {
      await apiRequest<UserOut>(`/users/${editingUser.user_id}`, {
        method: "PATCH",
        body: JSON.stringify({
          allowed_projects: editRlsProjects.length > 0 ? editRlsProjects : null,
        }),
      });
      setEditingUser(null);
      setMessage(`Alcance RLS actualizado para ${editingUser.username}.`);
      loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error actualizando RLS");
    }
  };

  const handleDisable = async (userId: number) => {
    try {
      await apiRequest(`/users/${userId}`, { method: "DELETE" });
      loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error deshabilitando usuario");
    }
  };

  const columns: ColumnDef<UserOut>[] = [
    { key: "u", header: "Usuario", render: (r) => <strong>{r.username}</strong> },
    { key: "n", header: "Nombre", render: (r) => r.full_name },
    { key: "org", header: "Organización", render: (r) => r.organization || "Prometheus Corporate" },
    { key: "mgr", header: "Admin / Gestor", render: (r) => r.managed_by || "-" },
    { key: "r", header: "Rol RBAC", render: (r) => <strong>{r.role}</strong> },
    {
      key: "mfa",
      header: "MFA",
      render: (r) => <StatusBadge value={r.mfa_enabled ? "ONLINE" : "INACTIVE"} />,
    },
    {
      key: "rls",
      header: "Alcance RLS (FR-002)",
      render: (r) =>
        r.role === "Admin" || r.role === "SuperAdmin" || !r.allowed_projects || r.allowed_projects.length === 0 ? (
          <span style={{ fontSize: 12, color: "var(--text-muted)" }}>Portafolio Completo</span>
        ) : (
          <span style={{ fontSize: 12, fontWeight: 600, color: ThemeColors.brand.primary }}>
            {r.allowed_projects.join(", ")}
          </span>
        ),
    },
    { key: "s", header: "Estado", render: (r) => <StatusBadge value={r.is_active ? "ACTIVE" : "DISABLED"} /> },
    {
      key: "act",
      header: "Acciones",
      render: (r) => (
        <div style={{ display: "flex", gap: 6 }}>
          {r.role !== "Admin" && r.role !== "SuperAdmin" && (
            <button
              type="button"
              className="btn"
              style={{ padding: "3px 8px", fontSize: 11 }}
              onClick={() => {
                setEditingUser(r);
                setEditRlsProjects(r.allowed_projects || []);
              }}
            >
              RLS
            </button>
          )}
          {r.is_active && r.username !== currentUser?.username ? (
            <button type="button" className="btn" style={{ padding: "3px 8px", fontSize: 11 }} onClick={() => handleDisable(r.user_id)}>
              Deshabilitar
            </button>
          ) : (
            <span style={{ color: "var(--text-muted)", fontSize: 11 }}>{r.is_active ? "Tu cuenta" : "Inactivo"}</span>
          )}
        </div>
      ),
    },
  ];

  const auditCols: ColumnDef<UserAuditOut>[] = [
    { key: "ts", header: "Fecha", render: (r) => new Date(r.created_at).toLocaleString() },
    { key: "u", header: "Usuario", render: (r) => <strong>{r.username}</strong> },
    { key: "a", header: "Evento", render: (r) => <StatusBadge value={r.action.includes("FAIL") ? "ERROR" : "SUCCESS"} /> },
    { key: "d", header: "Detalle", render: (r) => r.details || r.action },
  ];

  const activeUsers = users.filter((u) => u.is_active).length;
  const rlsScopedUsers = users.filter((u) => u.allowed_projects && u.allowed_projects.length > 0).length;
  const mfaUsers = users.filter((u) => u.mfa_enabled).length;

  return (
    <div>
      <h1 style={{ margin: "0 0 18px", fontSize: 22 }}>Administración de Usuarios, RBAC, RLS (FR-002) y MFA</h1>
      {message && <div className="card" style={{ borderColor: "var(--success)", color: "var(--success)", marginBottom: 14 }}>{message}</div>}
      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      <div className="kpi-grid">
        <KpiCard label="Usuarios Registrados" value={String(users.length)} hint={`${activeUsers} activos`} tone="primary" />
        <KpiCard label="Con RLS por Proyecto" value={String(rlsScopedUsers)} hint="Aislamiento FR-002" tone="primary" />
        <KpiCard label="Con MFA TOTP Activo" value={String(mfaUsers)} hint="RFC 6238 (FR-001)" tone="success" />
        <KpiCard label="Eventos Auditados" value={String(auditLogs.length)} tone="success" />
      </div>

      <form className="card" onSubmit={handleCreate} style={{ marginBottom: 20 }}>
        <h3 className="card-title">Crear Usuario con RBAC &amp; Row-Level Security</h3>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 10 }}>
          <input className="input" placeholder="Usuario" value={username} onChange={(e) => setUsername(e.target.value)} required />
          <input className="input" placeholder="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          <input className="input" placeholder="Nombre completo" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
          <input className="input" placeholder="Contraseña" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          <select className="select" value={role} onChange={(e) => setRole(e.target.value as Role)}>
            <option value="Analyst">Analyst</option>
            <option value="Engineer">Engineer</option>
            <option value="Director">Director</option>
            <option value="Executive">Executive</option>
            {isSuperAdmin && <option value="Admin">Admin (Administrador de Organización)</option>}
            {isSuperAdmin && <option value="SuperAdmin">SuperAdmin (Plataforma Global)</option>}
          </select>
          {isSuperAdmin && (
            <input
              className="input"
              placeholder="Organización (ej. Minera Sur)"
              value={organization}
              onChange={(e) => setOrganization(e.target.value)}
              required
            />
          )}
          <button className="btn btn-primary" type="submit">
            <UserPlus size={15} /> Crear
          </button>
        </div>

        {role !== "Admin" && role !== "SuperAdmin" && projects.length > 0 && (
          <div style={{ marginTop: 12 }}>
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 6 }}>
              Proyectos autorizados RLS (vacío = acceso al portafolio completo):
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {projects.map((p) => {
                const active = selectedRlsProjects.includes(p.project_id);
                return (
                  <button
                    key={p.project_id}
                    type="button"
                    className={`btn ${active ? "btn-primary" : ""}`}
                    style={{ padding: "4px 10px", fontSize: 11 }}
                    onClick={() => toggleProjectChip(selectedRlsProjects, p.project_id, setSelectedRlsProjects)}
                  >
                    {p.project_id}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </form>

      <div className="charts-grid-2">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 12, gap: 10, flexWrap: "wrap" }}>
            <h3 className="card-title" style={{ margin: 0 }}>Usuarios Registrados</h3>
            <input
              className="input"
              style={{ maxWidth: 220 }}
              placeholder="Buscar usuario..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <DataTable rows={users} columns={columns} keyExtractor={(r) => r.user_id} />
        </div>

        <div className="card">
          <h3 className="card-title">Bitácora Reciente de Seguridad y Accesos</h3>
          <DataTable rows={auditLogs} columns={auditCols} keyExtractor={(r) => r.audit_id} />
        </div>
      </div>

      <Modal
        open={Boolean(editingUser)}
        title={editingUser ? `Alcance Row-Level Security — ${editingUser.username}` : ""}
        subtitle="Selecciona los proyectos visibles para este usuario (vacío = acceso completo)"
        maxWidth={560}
        onClose={() => setEditingUser(null)}
        footer={
          <>
            <button type="button" className="btn" onClick={() => setEditRlsProjects([])}>
              Permitir Todos
            </button>
            <button type="button" className="btn btn-primary" onClick={handleSaveRls}>
              Guardar Alcance RLS
            </button>
          </>
        }
      >
        <div style={{ display: "flex", gap: DesignTokens.spacing.sm, flexWrap: "wrap" }}>
          {projects.map((p) => {
            const active = editRlsProjects.includes(p.project_id);
            return (
              <button
                key={p.project_id}
                type="button"
                className={`btn ${active ? "btn-primary" : ""}`}
                style={{ fontSize: 12 }}
                onClick={() => toggleProjectChip(editRlsProjects, p.project_id, setEditRlsProjects)}
              >
                {p.project_id} — {p.project_name}
              </button>
            );
          })}
        </div>
      </Modal>
    </div>
  );
};
export default UsersPage;
