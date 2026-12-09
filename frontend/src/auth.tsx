import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, maybeSignedIn, type AuthResponse, type User } from "./api";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  signup: (username: string, password: string) => Promise<void>;
  /** Take a login made elsewhere (Google or GitHub sign-in). */
  adopt: (res: AuthResponse) => void;
  logout: () => Promise<void>;
  refresh: () => Promise<void>; // reads /api/me again (after a payment, the plan changed)
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  // The login cookie cannot be read here (HttpOnly); the CSRF cookie beside it, or a login being moved from storage, says it may exist.
  const [loading, setLoading] = useState(() => maybeSignedIn());

  useEffect(() => {
    if (!loading) return;
    api.me().then(setUser).catch(() => setUser(null)).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.login(username, password);
    setUser(res.user);
  }, []);

  const signup = useCallback(async (username: string, password: string) => {
    const res = await api.signup(username, password);
    setUser(res.user);
  }, []);

  const adopt = useCallback((res: AuthResponse) => {
    setUser(res.user); // the server set the login cookie with this answer
    // The sign-in answer is the short form; /api/me adds the display name for the profile panel (owner, 30 November).
    api.me().then(setUser).catch(() => {});
  }, []);

  const logout = useCallback(async () => {
    setUser(null);
    await api.logout().catch(() => {});
  }, []);

  const refresh = useCallback(async () => { await api.me().then(setUser).catch(() => {}); }, []);

  return <AuthContext.Provider value={{ user, loading, login, signup, adopt, logout, refresh }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

/** What to call the learner on the page (owner, 8 December: "why is it showing 1809157 instead of my name"): the first
 * word of their display name (Google or GitHub's name, or the one they set); else the username, unless it is only
 * digits (a username made from an email like 1809157@college.ac.in); else nothing. */
export function firstName(user: { username: string; display_name?: string | null } | null | undefined): string | null {
  const shown = user?.display_name?.trim().split(/\s+/)[0];
  if (shown) return shown;
  return user && /[A-Za-z]/.test(user.username) ? user.username : null;
}
