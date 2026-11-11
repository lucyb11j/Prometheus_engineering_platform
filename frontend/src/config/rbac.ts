import { Role } from "../types/api";

export type Permission =
  | "analytics:read"
  | "reports:export"
  | "sources:read"
  | "sources:write"
  | "etl:read"
  | "etl:run"
  | "users:manage";

/**
 * Matriz única declarativa de permisos RBAC.
 * Evita duplicar vistas o componentes por cada perfil de usuario.
 */
export const ROLE_PERMISSIONS: Record<Permission, readonly Role[]> = {
  "analytics:read": ["Admin", "Executive", "Director", "Analyst", "Engineer"],
  "reports:export": ["Admin", "Executive", "Director", "Analyst"],
  "sources:read": ["Admin", "Engineer", "Director", "Analyst"],
  "sources:write": ["Admin", "Engineer"],
  "etl:read": ["Admin", "Engineer", "Director", "Analyst"],
  "etl:run": ["Admin", "Engineer"],
  "users:manage": ["Admin"],
};

export type PageId =
  | "dashboard"
  | "operations"
  | "assets"
  | "forecasting"
  | "advanced"
  | "digital-twin"
  | "sources-etl"
  | "users";

export interface NavItemConfig {
  id: PageId;
  label: string;
  permission: Permission;
}

export const NAV_ITEMS: readonly NavItemConfig[] = [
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
