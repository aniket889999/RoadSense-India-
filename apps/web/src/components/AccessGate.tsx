'use client';

import { FormEvent, ReactNode, useCallback, useEffect, useState } from 'react';

const URL = `${process.env.NEXT_PUBLIC_API_URL || ''}/api/v1/auth/session`;

interface SessionState { required: boolean; authenticated: boolean }

/** Shows a sign-in screen only when the API has an access key configured. */
export default function AccessGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState | null>(null);
  const [key, setKey] = useState('');
  const [error, setError] = useState('');

  const check = useCallback(async () => {
    try {
      const res = await fetch(URL, { credentials: 'include', cache: 'no-store' });
      // An unreachable or older API is not a sign-in problem: let the dashboard show its own error.
      setState(res.ok ? await res.json() : { required: false, authenticated: true });
    } catch {
      setState({ required: false, authenticated: true });
    }
  }, []);

  useEffect(() => {
    check();
    const timer = setInterval(check, 60_000);
    window.addEventListener('focus', check);
    return () => { clearInterval(timer); window.removeEventListener('focus', check); };
  }, [check]);

  const signIn = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    const res = await fetch(URL, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ access_key: key }),
    });
    if (!res.ok) {
      setError((await res.json().catch(() => null))?.detail || 'Sign-in failed.');
      return;
    }
    setKey('');
    setState(await res.json());
  };

  const signOut = async () => {
    await fetch(URL, { method: 'DELETE', credentials: 'include' });
    check();
  };

  if (!state) return null;
  if (!state.authenticated) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-command-bg">
        <form onSubmit={signIn} className="w-full max-w-sm space-y-3 rounded-2xl border border-command-border bg-command-surface p-6">
          <h1 className="text-lg font-semibold text-command-text">RoadSense sign-in</h1>
          <label className="block text-sm text-command-muted" htmlFor="access-key">Access key</label>
          <input id="access-key" type="password" autoComplete="current-password" value={key}
            onChange={(e) => setKey(e.target.value)}
            className="w-full rounded-lg border border-command-border bg-command-bg px-3 py-2 text-command-text" />
          {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
          <button type="submit" disabled={!key} className="w-full rounded-lg bg-brand px-3 py-2 text-sm font-medium text-white disabled:opacity-40">
            Sign in
          </button>
        </form>
      </main>
    );
  }
  return (
    <>
      {children}
      {state.required && (
        <button onClick={signOut} className="fixed bottom-3 right-3 z-50 rounded-full border border-command-border bg-command-surface px-3 py-1.5 text-xs text-command-muted">
          Sign out
        </button>
      )}
    </>
  );
}
