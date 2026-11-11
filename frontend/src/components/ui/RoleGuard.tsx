import React from "react";
import { hasPermission, Permission } from "../../config/rbac";
import { useAuth } from "../../context/AuthContext";

interface RoleGuardProps {
  permission: Permission;
  fallback?: React.ReactNode;
  children: React.ReactNode;
}

/**
 * Componente único RBAC: oculta o sustituye controles si el rol actual
 * no posee el permiso requerido.
 */
export const RoleGuard: React.FC<RoleGuardProps> = ({ permission, fallback = null, children }) => {
  const { user } = useAuth();
  if (!hasPermission(user?.role, permission)) {
    return <>{fallback}</>;
  }
  return <>{children}</>;
};

