// @ts-nocheck
// Wrap the whole app: shows the sign-in page until someone is logged in, then the app plus a small
// "signed in as" chip with a sign-out button. Skipped in mock mode.
import { useEffect, useState } from 'react';
import { isMock } from '../api/client';
import { getMe, logout } from '../auth';
import Login from './Login';

const ROLE = { admin: 'Dispatcher', responder: 'Responder', hospital: 'Hospital' };

export default function RequireLogin({ children }) {
  const [me, setMe] = useState(getMe());

  useEffect(() => {
    const expired = () => setMe(null);
    window.addEventListener('auth:expired', expired);
    return () => window.removeEventListener('auth:expired', expired);
  }, []);

  if (isMock) return children;
  if (!me) return <Login onDone={setMe} />;

  return (
    <>
      {children}
      <div style={{ position: 'fixed', left: 12, bottom: 12, zIndex: 2000, display: 'flex', alignItems: 'center', gap: 10, padding: '6px 10px', borderRadius: 8, background: '#17212D', border: '1px solid #2A3746', color: '#E8EDF2', fontSize: 13, fontFamily: "'Atkinson Hyperlegible', system-ui, sans-serif" }}>
        <span>
          {me.name}, {ROLE[me.role] || me.role}
          {me.hospital ? ` at ${me.hospital}` : ''}
        </span>
        <button onClick={logout} style={{ background: 'transparent', border: '1px solid #2A3746', color: '#E8EDF2', borderRadius: 6, padding: '3px 8px', cursor: 'pointer', fontFamily: 'inherit' }}>
          Sign out
        </button>
      </div>
    </>
  );
}
