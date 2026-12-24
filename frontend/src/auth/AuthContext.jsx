import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  api,
  SESSION_EXPIRED_EVENT,
  TOKEN_KEY,
  USER_SESSION_EXPIRED_EVENT,
  USER_TOKEN_KEY,
} from "../lib/api";

const AuthContext = createContext(null);

function readValidToken(storageKey) {
  try {
    const token = localStorage.getItem(storageKey);
    if (!token) return null;
    const payload = JSON.parse(
      atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))
    );
    if (!payload.exp || payload.exp * 1000 <= Date.now()) {
      localStorage.removeItem(storageKey);
      return null;
    }
    return token;
  } catch {
    try {
      localStorage.removeItem(storageKey);
    } catch {
      // Ignore storage errors.
    }
    return null;
  }
}

function readStoredUser(token) {
  if (!token) return null;
  try {
    const payload = JSON.parse(
      atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))
    );
    return {
      user_id: payload.user_id || payload.sub,
      name: payload.name || "Shopper",
      email: payload.email || "",
      role: payload.role || "user",
    };
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => readValidToken(TOKEN_KEY));
  const [userToken, setUserToken] = useState(() => readValidToken(USER_TOKEN_KEY));
  const [user, setUser] = useState(() => readStoredUser(readValidToken(USER_TOKEN_KEY)));

  const login = useCallback(async (username, password) => {
    const { data } = await api.post("/admin/login", { username, password });
    localStorage.setItem(TOKEN_KEY, data.access_token);
    setToken(data.access_token);
    return data;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.post("/admin/logout");
    } catch {
      // Clear local session even if server unreachable.
    } finally {
      localStorage.removeItem(TOKEN_KEY);
      setToken(null);
    }
  }, []);

  const userLogin = useCallback(async (email, password) => {
    const { data } = await api.post("/auth/login", { email, password });
    localStorage.setItem(USER_TOKEN_KEY, data.access_token);
    setUserToken(data.access_token);
    setUser(data.user);
    return data;
  }, []);

  const userRegister = useCallback(async (payload) => {
    const { data } = await api.post("/auth/register", payload);
    localStorage.setItem(USER_TOKEN_KEY, data.access_token);
    setUserToken(data.access_token);
    setUser(data.user);
    return data;
  }, []);

  const userLogout = useCallback(async () => {
    try {
      await api.post("/auth/logout");
    } catch {
      // Clear local session even if server unreachable.
    } finally {
      localStorage.removeItem(USER_TOKEN_KEY);
      setUserToken(null);
      setUser(null);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    if (!userToken) return null;
    try {
      const { data } = await api.get("/auth/me");
      setUser(data.user);
      return data.user;
    } catch {
      return null;
    }
  }, [userToken]);

  useEffect(() => {
    const handleAdminExpired = () => setToken(null);
    const handleUserExpired = () => {
      setUserToken(null);
      setUser(null);
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, handleAdminExpired);
    window.addEventListener(USER_SESSION_EXPIRED_EVENT, handleUserExpired);
    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleAdminExpired);
      window.removeEventListener(USER_SESSION_EXPIRED_EVENT, handleUserExpired);
    };
  }, []);

  useEffect(() => {
    if (userToken) {
      refreshUser();
    }
  }, [userToken, refreshUser]);

  const value = useMemo(
    () => ({
      token,
      isAuthenticated: Boolean(token),
      login,
      logout,
      userToken,
      user,
      setUser,
      isUserAuthenticated: Boolean(userToken),
      userLogin,
      userRegister,
      userLogout,
      refreshUser,
    }),
    [token, login, logout, userToken, user, userLogin, userRegister, userLogout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
