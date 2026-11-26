import { createContext, useContext, useState } from 'react';

const STORAGE_KEY = 'beaver_workspace';

const AuthContext = createContext(null);

function readWorkspace() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(readWorkspace);
  const [loading] = useState(false);

  const signIn = async (name, apiKey) => {
    const next = {
      name: (name || '').trim() || 'Local user',
      apiKey: (apiKey || '').trim(),
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    setUser(next);
    return next;
  };

  const updateApiKey = (apiKey) => {
    setUser((current) => {
      if (!current) return current;
      const next = { ...current, apiKey: (apiKey || '').trim() };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      return next;
    });
  };

  const signOut = async () => {
    localStorage.removeItem(STORAGE_KEY);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, signIn, updateApiKey, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

// Context modules export the provider component and its hook together.
// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
