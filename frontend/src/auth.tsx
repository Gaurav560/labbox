import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, ApiError, maybeSignedIn, type AuthResponse, type User } from "./api";

const ASK_AGAIN_MS = 4000;

interface AuthState {
  user: User | null;
  loading: boolean;
  /** Still loading because the server gives no answer (a release, no network). It is asked again every few seconds. */
  noAnswer: boolean;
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
  const [noAnswer, setNoAnswer] = useState(false);
  const asking = useRef(loading); // over with the first answer, or with a sign-in made meanwhile: a late answer must not undo it
  const found = useCallback((who: User | null) => {
    asking.current = false;
    setUser(who);
    setLoading(false);
  }, []);

  // Only a 401 means "signed out". No answer at all, or a server that is starting again, says nothing about the login: the
  // page waits and asks again, so nobody lands on the login page during a release.
  useEffect(() => {
    let timer = 0, left = false;
    const ask = () => api.me().then((who) => { if (!left && asking.current) found(who); }).catch((e) => {
      if (left || !asking.current) return;
      if (e instanceof ApiError && e.status === 401) return found(null);
      setNoAnswer(true);
      timer = window.setTimeout(ask, ASK_AGAIN_MS);
    });
    if (asking.current) void ask();
    return () => { left = true; window.clearTimeout(timer); };
  }, [found]);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.login(username, password);
    found(res.user);
  }, [found]);

  const signup = useCallback(async (username: string, password: string) => {
    const res = await api.signup(username, password);
    found(res.user);
  }, [found]);

  const adopt = useCallback((res: AuthResponse) => {
    found(res.user); // the server set the login cookie with this answer
    // The sign-in answer is the short form; /api/me adds the display name for the profile panel (owner, 30 November).
    api.me().then(setUser).catch(() => {});
  }, [found]);

  const logout = useCallback(async () => {
    setUser(null);
    await api.logout().catch(() => {});
  }, []);

  const refresh = useCallback(async () => { await api.me().then(setUser).catch(() => {}); }, []);

  return <AuthContext.Provider value={{ user, loading, noAnswer, login, signup, adopt, logout, refresh }}>{children}</AuthContext.Provider>;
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
