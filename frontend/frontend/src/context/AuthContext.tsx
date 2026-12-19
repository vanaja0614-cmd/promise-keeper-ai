import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, clearStoredToken, getStoredToken, setStoredToken } from "../services/api";

export type AuthUser = {
  id: number;
  name: string;
  email: string;
  role: string;
};

type TokenResponse = {
  access_token: string;
  token_type: string;
  user: AuthUser;
};

type AuthContextValue = {
  user: AuthUser | null;
  token: string | null;
  backendMode: boolean;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const backendMode = (import.meta.env.VITE_API_MODE || "demo") === "backend";
  const [token, setToken] = useState<string | null>(() => (backendMode ? getStoredToken() : null));
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() => backendMode && Boolean(getStoredToken()));

  const clearSession = useCallback(() => {
    clearStoredToken();
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    if (!backendMode) {
      setIsLoading(false);
      return;
    }

    const onUnauthorized = () => {
      clearSession();
    };
    window.addEventListener("pk:unauthorized", onUnauthorized);
    return () => window.removeEventListener("pk:unauthorized", onUnauthorized);
  }, [backendMode, clearSession]);

  useEffect(() => {
    if (!backendMode) return;
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }
    let cancelled = false;
    setIsLoading(true);
    api
      .get<AuthUser>("/api/v1/auth/me")
      .then((me) => {
        if (!cancelled) setUser(me);
      })
      .catch(() => {
        if (!cancelled) clearSession();
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [backendMode, token, clearSession]);

  const login = useCallback(
    async (email: string, password: string) => {
      if (!backendMode) {
        setUser({ id: 0, name: "Demo Account", email: email || "maya@promise.ai", role: "agent" });
        return;
      }
      const result = await api.post<TokenResponse>("/api/v1/auth/login", { email, password });
      setStoredToken(result.access_token);
      setToken(result.access_token);
      setUser(result.user);
    },
    [backendMode],
  );

  const register = useCallback(
    async (name: string, email: string, password: string) => {
      if (!backendMode) {
        setUser({ id: 0, name: name || "Demo Account", email: email || "maya@promise.ai", role: "agent" });
        return;
      }
      const result = await api.post<TokenResponse>("/api/v1/auth/register", { name, email, password });
      setStoredToken(result.access_token);
      setToken(result.access_token);
      setUser(result.user);
    },
    [backendMode],
  );

  const logout = useCallback(async () => {
    if (backendMode && getStoredToken()) {
      try {
        await api.post("/api/v1/auth/logout", {});
      } catch {
        // Ignore network/already-expired errors during client logout cleanup
      }
    }
    clearSession();
  }, [backendMode, clearSession]);

  const isAuthenticated = !backendMode || Boolean(token && user);

  const value = useMemo(
    () => ({
      user,
      token,
      backendMode,
      isAuthenticated,
      isLoading,
      login,
      register,
      logout,
    }),
    [user, token, backendMode, isAuthenticated, isLoading, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
