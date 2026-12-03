
import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { isMock } from '../api/client';
import { getMe, logout } from '../auth';
import type { Me } from '../auth';
import Login from './Login';

const ROLE: Record<Me['role'], string> = {
  admin: 'Dispatcher',
  responder: 'Responder',
  hospital: 'Hospital',
};

const DASHBOARD: Record<Me['role'], string> = {
  admin: '/command',
  responder: '/responder',
  hospital: '/hospital',
};

export default function RequireLogin({
  children,
}: {
  children: ReactNode;
}) {
  const [me, setMe] = useState<Me | null>(getMe());
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    const expired = () => setMe(null);
    window.addEventListener('auth:expired', expired);
    return () => window.removeEventListener('auth:expired', expired);
  }, []);

  useEffect(() => {
    if (!isMock && me && ['/', '/login'].includes(location.pathname)) {
      navigate(DASHBOARD[me.role], { replace: true });
    }
  }, [me, location.pathname, navigate]);

  if (isMock) return children;

  if (!me) {
    return (
      <Login
        onDone={(user: Me) => {
          setMe(user);
          navigate(DASHBOARD[user.role], { replace: true });
        }}
      />
    );
  }

  return (
    <>
      {children}
      <div
        style={{
          position: 'fixed',
          left: 12,
          bottom: 12,
          zIndex: 2000,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          padding: '6px 10px',
          borderRadius: 8,
          background: '#17212D',
          border: '1px solid #2A3746',
          color: '#E8EDF2',
          fontSize: 13,
          fontFamily: "'Atkinson Hyperlegible', system-ui, sans-serif",
        }}
      >
        <span>
          {me.name}, {ROLE[me.role]}
          {me.hospital ? ` at ${me.hospital}` : ''}
        </span>
        <button
          onClick={logout}
          style={{
            background: 'transparent',
            border: '1px solid #2A3746',
            color: '#E8EDF2',
            borderRadius: 6,
            padding: '3px 8px',
            cursor: 'pointer',
            fontFamily: 'inherit',
          }}
        >
          Sign out
        </button>
      </div>
    </>
  );
}
