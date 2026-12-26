import React, { createContext, useContext, useEffect, useState } from 'react';
import { AdminUser, apiRequest, getAccessToken, setAccessToken } from './api';

interface AuthContextValue {
  admin: AdminUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  hasPermission: (perm: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [admin, setAdmin] = useState<AdminUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const tok = getAccessToken();
    if (!tok) {
      setLoading(false);
      return;
    }
    apiRequest<AdminUser>('/admin/me')
      .then(setAdmin)
      .catch(() => {
        setAccessToken(null);
        setAdmin(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const tokens = await apiRequest<{ access_token: string }>('/admin/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setAccessToken(tokens.access_token);
    const me = await apiRequest<AdminUser>('/admin/me');
    setAdmin(me);
  };

  const logout = () => {
    setAccessToken(null);
    setAdmin(null);
  };

  const hasPermission = (perm: string) =>
    Boolean(admin?.is_superadmin || admin?.permissions.includes(perm));

  return (
    <AuthContext.Provider value={{ admin, loading, login, logout, hasPermission }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
