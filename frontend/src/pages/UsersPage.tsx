import React, { useCallback, useEffect, useState } from "react";
import { UserPlus } from "lucide-react";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { Role, UserAuditOut, UserOut } from "../types/api";

export const UsersPage: React.FC = () => {
  const [users, setUsers] = useState<UserOut[]>([]);
  const [auditLogs, setAuditLogs] = useState<UserAuditOut[]>([]);
  const [search, setSearch] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("Analyst");
  const [error, setError] = useState<string | null>(null);

  const loadUsers = useCallback(() => {
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    Promise.all([
      apiRequest<UserOut[]>(`/users${qs}`),
      apiRequest<UserAuditOut[]>("/users/audit?limit=15"),
    ])
      .then(([u, a]) => {
        setUsers(u);
        setAuditLogs(a);
      })
      .catch((err) => setError(err.message));
  }, [search]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<UserOut>("/users", {
        method: "POST",
        body: JSON.stringify({ username, email, full_name: fullName, password, role }),
      });
      setUsername("");
      setEmail("");
      setFullName("");
      setPassword("");
      loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error creando usuario");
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
    { key: "e", header: "Email", render: (r) => r.email },
    { key: "r", header: "Rol RBAC", render: (r) => r.role },
    { key: "s", header: "Estado", render: (r) => <StatusBadge value={r.is_active ? "ACTIVE" : "DISABLED"} /> },
    {
      key: "act",
      header: "Acciones",
      render: (r) =>
        r.is_active ? (
          <button className="btn" onClick={() => handleDisable(r.user_id)}>Deshabilitar</button>
        ) : (
          <span style={{ color: "var(--text-muted)" }}>Inactivo</span>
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
  const admins = users.filter((u) => u.role === "Admin").length;

  return (
    <div>
      <h1 style={{ margin: "0 0 18px", fontSize: 22 }}>Administración de Usuarios, Roles RBAC y Auditoría</h1>
      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      <div className="kpi-grid">
        <KpiCard label="Usuarios Registrados" value={String(users.length)} hint={`${activeUsers} activos`} tone="primary" />
        <KpiCard label="Administradores" value={String(admins)} tone="warning" />
        <KpiCard label="Eventos Auditados" value={String(auditLogs.length)} tone="success" />
      </div>

      <form className="card" onSubmit={handleCreate} style={{ marginBottom: 20 }}>
        <h3 className="card-title">Crear Usuario</h3>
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
            <option value="Admin">Admin</option>
          </select>
          <button className="btn btn-primary" type="submit">
            <UserPlus size={15} /> Crear
          </button>
        </div>
      </form>

      <div className="charts-grid-2">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 12 }}>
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
    </div>
  );
};
export default UsersPage;
