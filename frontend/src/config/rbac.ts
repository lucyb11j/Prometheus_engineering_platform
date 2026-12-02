import { Role } from "../types/api";

export type Permission =
  | "analytics:read"
  | "reports:export"
  | "sources:read"
  | "sources:write"
  | "etl:read"
  | "etl:run"
  | "users:manage"
  | "platform:superadmin"
  | "ml:manage"
  | "digital_twin:manage";

/**
 * Matriz única declarativa de permisos RBAC Jerárquico:
 * - SuperAdmin: Control exclusivo de plataforma, ingesta/subida de archivos, fallos, tiempos de ejecución ML/Gemelo Digital y gestión Multi-Admin.
 * - Admin: Administrador de su propia organización (gestiona usuarios Executive/Director/Analyst/Engineer dentro de su unidad).
 * - Executive / Director / Analyst / Engineer: Usuarios de negocio/operación subordinados a su Admin con RLS opcional por proyecto.
 */
export const ROLE_PERMISSIONS: Record<Permission, readonly Role[]> = {
  "analytics:read": ["SuperAdmin", "Admin", "Executive", "Director", "Analyst", "Engineer"],
  "reports:export": ["SuperAdmin", "Admin", "Executive", "Director", "Analyst"],
  "sources:read": ["SuperAdmin", "Admin", "Director", "Engineer"],
  "sources:write": ["SuperAdmin"],
  "etl:read": ["SuperAdmin", "Admin", "Director", "Engineer"],
  "etl:run": ["SuperAdmin"],
  "users:manage": ["SuperAdmin", "Admin"],
  "platform:superadmin": ["SuperAdmin"],
  "ml:manage": ["SuperAdmin"],
  "digital_twin:manage": ["SuperAdmin"],
};

export type PageId =
  | "dashboard"
  | "operations"
  | "assets"
  | "forecasting"
  | "advanced"
  | "digital-twin"
  | "sources-etl"
  | "users"
  | "superadmin";

export interface NavItemConfig {
  id: PageId;
  label: string;
  permission: Permission;
}

export const NAV_ITEMS: readonly NavItemConfig[] = [
  { id: "superadmin", label: "Consola SuperAdmin", permission: "platform:superadmin" },
  { id: "dashboard", label: "Resumen Ejecutivo", permission: "analytics:read" },
  { id: "operations", label: "Costos y Riesgos", permission: "analytics:read" },
  { id: "assets", label: "Equipos y Talento", permission: "analytics:read" },
  { id: "forecasting", label: "Forecasting ML", permission: "analytics:read" },
  { id: "advanced", label: "Simulación & Copilot", permission: "analytics:read" },
  { id: "digital-twin", label: "Gemelo Digital", permission: "analytics:read" },
  { id: "sources-etl", label: "Fuentes Reales y ETL", permission: "sources:read" },
  { id: "users", label: "Usuarios y RBAC", permission: "users:manage" },
];

export function hasPermission(role: Role | undefined, permission: Permission): boolean {
  if (!role) return false;
  return ROLE_PERMISSIONS[permission].includes(role);
}
