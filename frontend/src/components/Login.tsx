// @ts-nocheck
import { useState } from 'react';
import { login } from '../auth';

const C = { ink: '#0F1620', panel: '#17212D', line: '#2A3746', text: '#E8EDF2', muted: '#8A99A8', accent: '#4CC9F0', bad: '#E5484D' };
const FONT = "'Atkinson Hyperlegible', system-ui, -apple-system, sans-serif";

export default function Login({ onDone }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      onDone(await login(username, password));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const field = { width: '100%', boxSizing: 'border-box', padding: '10px 12px', borderRadius: 6, border: `1px solid ${C.line}`, background: C.ink, color: C.text, fontSize: 16, fontFamily: 'inherit' };

  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', background: C.ink, fontFamily: FONT, color: C.text, padding: 16 }}>
      <form onSubmit={submit} style={{ width: '100%', maxWidth: 360, background: C.panel, border: `1px solid ${C.line}`, borderRadius: 10, padding: 24, display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <img src="/logo-mark.svg" alt="" width={36} height={36} onError={(e) => (e.currentTarget.style.display = 'none')} />
          <div>
            <div style={{ fontSize: 20, fontWeight: 700 }}>Emergency Response Network</div>
            <div style={{ fontSize: 13, color: C.muted }}>Sign in as dispatcher, responder or hospital</div>
          </div>
        </div>
        <label style={{ fontSize: 14 }}>
          Username
          <input style={{ ...field, marginTop: 6 }} value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoFocus required />
        </label>
        <label style={{ fontSize: 14 }}>
          Password
          <input style={{ ...field, marginTop: 6 }} type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
        </label>
        {error && <div role="alert" style={{ color: C.bad, fontSize: 14 }}>{error}</div>}
        <button type="submit" disabled={busy} style={{ padding: '11px 14px', borderRadius: 6, border: `1px solid ${C.accent}`, background: C.accent, color: '#0A0F16', fontWeight: 700, fontSize: 16, cursor: busy ? 'wait' : 'pointer', fontFamily: 'inherit' }}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </div>
  );
}
