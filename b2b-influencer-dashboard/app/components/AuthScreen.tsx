'use client';

import React, { useState } from 'react';
import { ArrowLeft, Eye, EyeOff, FlaskConical, Loader2, Lock, Mail, User } from 'lucide-react';
import { getHealth, login, register } from '../lib/api';
import { useApi } from '../lib/useApi';
import { ApiError } from '../lib/http';

interface AuthScreenProps {
  /** Receives a fresh token; resolves once the session is verified, rejects if it is not. */
  onLogin: (token: string) => Promise<void>;
  onBackToLanding: () => void;
  /** Shown above the form, e.g. after a session expired. */
  notice?: string;
}

/** Mirrors the backend policy (models/requests.py check_password); the backend still decides. */
export function passwordProblem(password: string, username: string): string | null {
  if (new TextEncoder().encode(password).length > 72) return 'Password must be at most 72 bytes (bcrypt limit); use fewer or simpler characters.';
  if (password.length < 8) return 'Password must be at least 8 characters long.';
  if (password.trim() !== password) return 'Password must not start or end with a space.';
  if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) return 'Password must contain at least one letter and one digit.';
  if (username && password.toLowerCase().includes(username.toLowerCase())) return 'Password must not contain your username.';
  return null;
}

function messageOf(err: unknown, fallback: string): string {
  if (err instanceof ApiError) return err.message;
  return err instanceof Error && err.message ? err.message : fallback;
}

export function AuthScreen({
  onLogin,
  onBackToLanding,
  notice,
}: AuthScreenProps) {
  const [mode, setMode] = useState<'signin' | 'signup'>('signin');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const health = useApi((signal) => getHealth({ signal }), 'health');

  const switchMode = (newMode: 'signin' | 'signup') => {
    setMode(newMode);
    setError(null);
    setSuccess(null);
    setPassword('');
    setConfirmPassword('');
    setShowPassword(false);
    setShowConfirm(false);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setLoading(true);

    const cleanUsername = username.trim();
    if (!cleanUsername) {
      setError('Username cannot be empty.');
      setLoading(false);
      return;
    }

    if (mode === 'signup') {
      if (cleanUsername.length < 3) {
        setError('Username must be at least 3 characters long.');
        setLoading(false);
        return;
      }
      const policy = passwordProblem(password, cleanUsername);
      if (policy) {
        setError(policy);
        setLoading(false);
        return;
      }
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
        setError('Enter a valid e-mail address.');
        setLoading(false);
        return;
      }
      if (password !== confirmPassword) {
        setError('Passwords do not match. Please re-enter.');
        setLoading(false);
        return;
      }

      try {
        const data = await register(cleanUsername, password, email.trim());
        setSuccess('Account created. Signing you in…');
        await onLogin(data.access_token);
      } catch (err: unknown) {
        setSuccess(null);
        setError(messageOf(err, 'Registration failed.'));
      } finally {
        setLoading(false);
      }
    } else {
      try {
        const data = await login(cleanUsername, password);
        await onLogin(data.access_token);
      } catch (err: unknown) {
        setError(messageOf(err, 'Login failed. Check your credentials.'));
      } finally {
        setLoading(false);
      }
    }
  };

  const field = 'h-10 w-full rounded-lg border border-line bg-bg pl-9 pr-3 text-sm text-fg placeholder:text-faint focus:border-accent focus:outline-none';
  const isUp = mode === 'signup';
  return (
    <div className="flex min-h-screen flex-col bg-bg text-fg">
      <header className="flex items-center justify-between border-b border-line px-5 py-3 sm:px-8">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/15 text-accent"><FlaskConical className="h-4 w-4" aria-hidden="true" /></span>
          <span className="flex flex-col leading-tight">
            <span className="text-sm font-semibold">GraphIQ</span>
            <span className="text-[11px] text-muted">Influencer intelligence</span>
          </span>
        </div>
        <button type="button" onClick={onBackToLanding}
          className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm text-fg-2 hover:bg-elevated hover:text-fg cursor-pointer">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />Return to Landing
        </button>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-md">
          <div className="mb-6 text-center">
            <h1 className="text-2xl font-semibold tracking-tight">{isUp ? 'Create your account' : 'Sign in to GraphIQ'}</h1>
            <p className="mt-1.5 text-sm text-muted">{isUp ? 'Accounts are stored by the GraphIQ backend; your campaigns are private to you.' : 'Use the username and password of your GraphIQ account.'}</p>
          </div>
          <div className="rounded-xl border border-line bg-card p-6 shadow-2xl">
            <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate aria-label={isUp ? 'Create account' : 'Sign in'}>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="auth-username" className="text-xs font-medium text-muted">Username</label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-faint" aria-hidden="true" />
                  <input id="auth-username" type="text" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)}
                    placeholder={isUp ? 'Choose a username (3+ characters)' : 'Your username'} required className={field} />
                </div>
                {!isUp && <span className="text-xs text-faint">Sign-in uses your username; the API does not accept e-mail logins.</span>}
              </div>
              {isUp && (
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="auth-email" className="text-xs font-medium text-muted">E-mail</label>
                  <div className="relative">
                    <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-faint" aria-hidden="true" />
                    <input id="auth-email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@company.com" required className={field} />
                  </div>
                </div>
              )}
              <div className="flex flex-col gap-1.5">
                <label htmlFor="auth-password" className="text-xs font-medium text-muted">Password</label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-faint" aria-hidden="true" />
                  <input id="auth-password" type={showPassword ? 'text' : 'password'} autoComplete={isUp ? 'new-password' : 'current-password'}
                    value={password} onChange={(e) => setPassword(e.target.value)} placeholder={isUp ? 'Create a password' : 'Your password'} required className={`${field} pr-10`} />
                  <button type="button" onClick={() => setShowPassword(!showPassword)} aria-pressed={showPassword}
                    aria-label={showPassword ? 'Hide password' : 'Show password'} title={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute right-1 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-muted hover:text-fg cursor-pointer">
                    {showPassword ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
                  </button>
                </div>
                {isUp && <span className="text-xs text-faint">8–72 bytes, with a letter and a digit, and not containing your username.</span>}
              </div>
              {isUp && (
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="auth-confirm" className="text-xs font-medium text-muted">Confirm password</label>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-faint" aria-hidden="true" />
                    <input id="auth-confirm" type={showConfirm ? 'text' : 'password'} autoComplete="new-password" value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)} placeholder="Repeat the password" required className={`${field} pr-10`} />
                    <button type="button" onClick={() => setShowConfirm(!showConfirm)} aria-pressed={showConfirm}
                      aria-label={showConfirm ? 'Hide password confirmation' : 'Show password confirmation'} title={showConfirm ? 'Hide password confirmation' : 'Show password confirmation'}
                      className="absolute right-1 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-muted hover:text-fg cursor-pointer">
                      {showConfirm ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
                    </button>
                  </div>
                </div>
              )}

              {notice && !error && <div role="status" className="rounded-lg border border-warning/40 bg-warning/10 px-3 py-2 text-xs text-warning">{notice}</div>}
              {error && <div role="alert" className="rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-red-200">{error}</div>}
              {success && <div role="status" className="rounded-lg border border-success/40 bg-success/10 px-3 py-2 text-xs text-success">{success}</div>}

              <button type="submit" disabled={loading}
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-accent px-4 text-sm font-semibold text-on-accent hover:bg-accent-hover disabled:opacity-50 cursor-pointer">
                {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
                {loading ? (isUp ? 'Registering…' : 'Signing in…') : (isUp ? 'Create Account' : 'Sign In')}
              </button>
            </form>
          </div>
          <p className="mt-5 text-center text-sm text-muted">
            {isUp ? 'Already have an account? ' : 'New to GraphIQ? '}
            <button type="button" onClick={() => switchMode(isUp ? 'signin' : 'signup')} className="font-medium text-accent hover:underline cursor-pointer">
              {isUp ? 'Sign in' : 'Create an account'}
            </button>
          </p>
        </div>
      </main>

      <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-5 py-3 text-xs text-faint sm:px-8">
        <span>JWT sessions · bcrypt-hashed passwords</span>
        <span className="inline-flex items-center gap-1.5">
          <span className={`h-1.5 w-1.5 rounded-full ${health.status === 'success' ? 'bg-success' : health.status === 'error' ? 'bg-danger' : 'bg-faint'}`} aria-hidden="true" />
          API {health.status === 'success' && health.data ? `online v${health.data.version}${health.data.graph_loaded ? '' : ' (graph not loaded)'}` : health.status === 'error' ? 'unreachable' : 'checking…'}
        </span>
      </footer>
    </div>
  );
}
