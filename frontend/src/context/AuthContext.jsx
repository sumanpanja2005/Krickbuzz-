import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("kb_token"));
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem("kb_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(Boolean(localStorage.getItem("kb_token")));

  const logout = useCallback(() => {
    localStorage.removeItem("kb_token");
    localStorage.removeItem("kb_user");
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    const onExpired = () => logout();
    window.addEventListener("kb-auth-expired", onExpired);
    return () => window.removeEventListener("kb-auth-expired", onExpired);
  }, [logout]);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    api
      .get("/api/auth/me")
      .then((res) => {
        if (!cancelled) {
          setUser(res.data);
          localStorage.setItem("kb_user", JSON.stringify(res.data));
        }
      })
      .catch(() => {
        if (!cancelled) logout();
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token, logout]);

  const login = useCallback(async (email, password) => {
    const res = await api.post("/api/auth/login", { email, password });
    const { token: newToken, user: newUser } = res.data;
    localStorage.setItem("kb_token", newToken);
    localStorage.setItem("kb_user", JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
    return newUser;
  }, []);

  const signup = useCallback(async (name, email, password) => {
    const res = await api.post("/api/auth/signup", { name, email, password });
    const { token: newToken, user: newUser } = res.data;
    localStorage.setItem("kb_token", newToken);
    localStorage.setItem("kb_user", JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
    return newUser;
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        isAuthenticated: Boolean(user && token),
        isAdmin: user?.role === "admin",
        login,
        signup,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
