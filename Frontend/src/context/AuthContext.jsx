import { createContext, useContext, useEffect, useState } from "react";
import { api, tokenStore } from "../services/api";
import { businessService } from "../services/businessService";

const AuthContext = createContext(null);

// Who is logged in: the owner's business, or null
export function AuthProvider({ children }) {
  const [business, setBusiness] = useState(null);
  const [isChecking, setIsChecking] = useState(Boolean(tokenStore.get()));

  function logout() {
    tokenStore.clear();
    setBusiness(null);
  }

  function login({ token, business }) {
    tokenStore.set(token);
    setBusiness(business);
  }

  // A saved token: load the business it belongs to
  useEffect(() => {
    if (!tokenStore.get()) return;
    businessService
      .getBusiness()
      .then(setBusiness)
      .catch(logout)
      .finally(() => setIsChecking(false));
  }, []);

  // The token expired while working: log out
  useEffect(() => {
    const id = api.interceptors.response.use(undefined, (err) => {
      if (err.response?.status === 401 && tokenStore.get()) logout();
      return Promise.reject(err);
    });
    return () => api.interceptors.response.eject(id);
  }, []);

  return (
    <AuthContext.Provider value={{ business, setBusiness, isChecking, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  return useContext(AuthContext);
}
