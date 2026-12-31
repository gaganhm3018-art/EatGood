/**
 * Global authentication context.
 *
 * Keeps track of the logged-in user (including role and approval status).
 * On initial load, if a JWT exists in localStorage, we call GET /api/auth/me
 * to confirm the session is still valid (short-lived JWT may have expired).
 */

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, getStoredToken, setStoredToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return null;
    }
    try {
      const me = await apiFetch("/api/auth/me");
      setUser(me);
      return me;
    } catch {
      setStoredToken(null);
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const saveSession = useCallback((tokenResponse) => {
    setStoredToken(tokenResponse.access_token);
    setUser(tokenResponse.user);
    return tokenResponse.user;
  }, []);

  const login = useCallback(
    async (email, password) => {
      const data = await apiFetch("/api/auth/login", {
        method: "POST",
        body: { email, password },
        token: null,
      });
      return saveSession(data);
    },
    [saveSession]
  );

  const signupOwner = useCallback(
    async (payload) => {
      const data = await apiFetch("/api/auth/owner/signup", {
        method: "POST",
        body: payload,
        token: null,
      });
      return saveSession(data);
    },
    [saveSession]
  );

  const signupResident = useCallback(
    async (payload) => {
      const data = await apiFetch("/api/auth/resident/signup", {
        method: "POST",
        body: payload,
        token: null,
      });
      return saveSession(data);
    },
    [saveSession]
  );

  const logout = useCallback(() => {
    setStoredToken(null);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        signupOwner,
        signupResident,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider>.");
  }
  return ctx;
}
