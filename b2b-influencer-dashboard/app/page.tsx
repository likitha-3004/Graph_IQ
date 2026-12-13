'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { LandingPage } from './components/LandingPage';
import { DashboardView } from './components/DashboardView';
import { AuthScreen } from './components/AuthScreen';
import { getMe, logout as apiLogout, type UserResponse } from './lib/api';
import { onUnauthorized, setAuthToken } from './lib/http';
import { LoadingState } from './components/ui/StatePanel';
import { ToastProvider } from './components/ui/Toast';

const TOKEN_KEY = 'graphiq_token';

function readStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}
function storeToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem('graphiq_user'); // the username is never trusted from storage
  } catch {
    /* storage unavailable: session lives in memory only */
  }
}

type Session =
  | { status: 'checking' }
  | { status: 'anonymous'; notice?: string }
  | { status: 'authenticated'; user: UserResponse };

/**
 * Session flow: a stored token is only a candidate. It is validated with
 * /api/auth/me before the dashboard renders; an invalid or expired token is
 * cleared. Any later 401 from any API call ends the session (global handler in
 * lib/http.ts) and returns the user to the sign-in screen with a notice.
 */
export default function Page() {
  return (
    <ToastProvider>
      <App />
    </ToastProvider>
  );
}

function App() {
  const [view, setView] = useState<'landing' | 'auth' | 'dashboard'>('landing');
  const [session, setSession] = useState<Session>({ status: 'checking' });

  // A reload or a shared link inside the app (#/explorer…) reopens the app, not the landing page;
  // the session check below still decides between the app and sign-in.
  useEffect(() => {
    if (!/^#\/[a-z-]+/.test(window.location.hash)) return undefined;
    const t = setTimeout(() => setView('dashboard'), 0);
    return () => clearTimeout(t);
  }, []);
  const toLanding = useCallback(() => {
    if (window.location.hash) history.replaceState(null, '', window.location.pathname + window.location.search);
    setView('landing');
  }, []);

  const endSession = useCallback((notice?: string) => {
    setAuthToken(null);
    storeToken(null);
    setSession({ status: 'anonymous', notice });
  }, []);

  useEffect(() => {
    return onUnauthorized((reason) => {
      endSession(`Your session has ended (${reason}). Please sign in again.`);
      setView('auth');
    });
  }, [endSession]);

  useEffect(() => {
    const token = readStoredToken();
    let active = true;
    const controller = new AbortController();
    (async () => {
      if (!token) {
        if (active) setSession({ status: 'anonymous' });
        return;
      }
      setAuthToken(token);
      try {
        const user = await getMe({ signal: controller.signal });
        if (active) setSession({ status: 'authenticated', user });
      } catch {
        // 401 is handled globally; network or other errors also leave the user signed out,
        // because an unverified token must not unlock the dashboard.
        if (active) {
          setAuthToken(null);
          setSession((s) => (s.status === 'anonymous' ? s : { status: 'anonymous' }));
        }
      }
    })();
    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  const handleLogin = useCallback(async (token: string) => {
    setAuthToken(token);
    const user = await getMe(); // confirm the new token and load the real user record
    storeToken(token);
    setSession({ status: 'authenticated', user });
    setView('dashboard');
  }, []);

  const handleLogout = useCallback(async () => {
    try {
      await apiLogout(); // revokes the token server-side
    } catch {
      /* already invalid or backend unreachable: clear locally anyway */
    }
    endSession();
    toLanding();
  }, [endSession, toLanding]);

  const authenticated = session.status === 'authenticated';

  if (view === 'landing') {
    return (
      <LandingPage
        // While a stored token is still being verified, go to the dashboard view: it shows
        // "Verifying your session…" and then the dashboard, or sign-in if the token is invalid.
        // (Phase 10 fix: a quick click used to land on sign-in despite a valid token.)
        onLaunchDashboard={() => setView(session.status === 'anonymous' ? 'auth' : 'dashboard')}
        onOpenAuth={() => setView('auth')}
        token={authenticated ? 'session' : null}
        currentUser={authenticated ? session.user.username : ''}
      />
    );
  }

  if (session.status === 'checking') {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <LoadingState label="Verifying your session…" />
      </div>
    );
  }

  if (view === 'auth' || !authenticated) {
    return (
      <AuthScreen
        notice={session.status === 'anonymous' ? session.notice : undefined}
        onLogin={handleLogin}
        onBackToLanding={toLanding}
      />
    );
  }

  return (
    <DashboardView
      user={session.user}
      onBackToLanding={toLanding}
      onOpenAuth={() => setView('auth')}
      onLogout={handleLogout}
    />
  );
}
