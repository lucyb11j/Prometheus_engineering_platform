import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  apiRequest,
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
} from "../api/client";
import { TokenData, UserOut } from "../types/api";

interface AuthContextValue {
  user: UserOut | null;
  loading: boolean;
  login: (username: string, password: string, mfaCode?: string) => Promise<void>;
  refreshProfile: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserOut | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const clearSession = useCallback(() => {
    setStoredToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(clearSession);
  }, [clearSession]);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setLoading(false);
      return;
    }
    apiRequest<UserOut>("/auth/me")
      .then((profile) => setUser(profile))
      .catch(() => clearSession())
      .finally(() => setLoading(false));
  }, [clearSession]);

  const refreshProfile = useCallback(async () => {
    const profile = await apiRequest<UserOut>("/auth/me");
    setUser(profile);
  }, []);

  const login = useCallback(async (username: string, password: string, mfaCode?: string) => {
    const body: Record<string, string> = { username, password };
    if (mfaCode && mfaCode.trim()) {
      body.mfa_code = mfaCode.trim();
    }
    const tokenData = await apiRequest<TokenData>("/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    });
    setStoredToken(tokenData.access_token);
    const profile = await apiRequest<UserOut>("/auth/me");
    setUser(profile);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // Logout stateless sigue siendo seguro si el token ya expiró
    } finally {
      clearSession();
    }
  }, [clearSession]);

  return (
    <AuthContext.Provider value={{ user, loading, login, refreshProfile, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de AuthProvider");
  return ctx;
}

