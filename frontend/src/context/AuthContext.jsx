import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { apiRequest } from "../lib/api";

const STORAGE_KEY = "workflow-auth-session";
const AuthContext = createContext(null);

function loadStoredSession() {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return null;
  }
  try {
    return JSON.parse(raw);
  } catch {
    localStorage.removeItem(STORAGE_KEY);
    return null;
  }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(loadStoredSession());
  const [loading, setLoading] = useState(true);

  const persistSession = useCallback((nextSession) => {
    setSession(nextSession);
    if (nextSession) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(nextSession));
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
  }, []);

  const refreshSession = useCallback(async () => {
    const existing = loadStoredSession();
    if (!existing?.tokens?.refresh_token) {
      persistSession(null);
      return null;
    }
    const refreshed = await apiRequest("/auth/refresh", {
      method: "POST",
      body: { refresh_token: existing.tokens.refresh_token },
    });
    persistSession(refreshed);
    return refreshed;
  }, [persistSession]);

  useEffect(() => {
    const bootstrap = async () => {
      try {
        if (session?.tokens?.refresh_token) {
          await refreshSession();
        }
      } catch {
        persistSession(null);
      } finally {
        setLoading(false);
      }
    };
    bootstrap();
  }, []);

  const login = useCallback((payload) => apiRequest("/auth/login", { method: "POST", body: payload }), []);
  const register = useCallback((payload) => apiRequest("/auth/register", { method: "POST", body: payload }), []);

  const verifyOtp = useCallback(
    async (payload) => {
      const nextSession = await apiRequest("/auth/verify-otp", { method: "POST", body: payload });
      persistSession(nextSession);
      return nextSession;
    },
    [persistSession],
  );

  const signInWithGoogle = useCallback(
    async (idToken) => {
      const nextSession = await apiRequest("/auth/google", {
        method: "POST",
        body: { id_token: idToken },
      });
      persistSession(nextSession);
      return nextSession;
    },
    [persistSession],
  );

  const logout = useCallback(() => {
    persistSession(null);
  }, [persistSession]);

  const authenticatedRequest = useCallback(
    async (path, options = {}) => {
      try {
        return await apiRequest(path, {
          ...options,
          accessToken: session?.tokens?.access_token,
        });
      } catch (error) {
        if (error.status === 401 && session?.tokens?.refresh_token) {
          const refreshed = await refreshSession();
          return apiRequest(path, {
            ...options,
            accessToken: refreshed?.tokens?.access_token,
          });
        }
        throw error;
      }
    },
    [refreshSession, session],
  );

  const value = useMemo(
    () => ({
      loading,
      session,
      user: session?.user ?? null,
      login,
      register,
      verifyOtp,
      signInWithGoogle,
      refreshSession,
      logout,
      authenticatedRequest,
      isAuthenticated: Boolean(session?.tokens?.access_token),
    }),
    [
      authenticatedRequest,
      loading,
      login,
      logout,
      refreshSession,
      register,
      session,
      signInWithGoogle,
      verifyOtp,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return value;
}
