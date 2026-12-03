
import type { ReactNode } from 'react';
import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { TopBar, StatusBar } from './components/AppChrome';
import Home from './pages/Home';
import CommandCenter from './pages/CommandCenter';
import CameraDetection from './pages/CameraDetection';
import HospitalPortal from './pages/HospitalPortal';
import SimulationLab from './pages/SimulationLab';
import Analytics from './pages/Analytics';
import ResponderDashboard from './pages/ResponderDashboard';
import { getMe } from './auth';
import { isMock } from './api/client';
import { colors } from './theme';

type Role = 'admin' | 'hospital' | 'responder';

const dashboardByRole: Record<Role, string> = {
  admin: '/command',
  hospital: '/hospital',
  responder: '/responder',
};

function RoleRoute({
  roles,
  children,
}: {
  roles: Role[];
  children: ReactNode;
}) {
  // Preserve unrestricted navigation in demo/mock mode.
  if (isMock) return children;

  const me = getMe();

  if (!me) return <Navigate to="/" replace />;

  if (!roles.includes(me.role)) {
    return (
      <Navigate
        to={dashboardByRole[me.role] ?? '/'}
        replace
      />
    );
  }

  return children;
}

function Console() {
  const { pathname } = useLocation();
  const isCommand = pathname.startsWith('/command');

  const me = getMe();
  const defaultRoute = me
    ? dashboardByRole[me.role]
    : '/command';

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100vh',
        background: colors.background,
        color: colors.text,
      }}
    >
      <TopBar />

      <main
        data-skin={isCommand ? 'off' : 'on'}
        style={{
          flex: 1,
          minHeight: 0,
          overflow: 'auto',
          padding: isCommand ? 16 : 24,
        }}
      >
        <Routes>
          <Route
            path="/command"
            element={
              <RoleRoute roles={['admin']}>
                <CommandCenter />
              </RoleRoute>
            }
          />

          <Route
            path="/camera"
            element={
              <RoleRoute roles={['admin']}>
                <CameraDetection />
              </RoleRoute>
            }
          />

          <Route
            path="/hospital"
            element={
              <RoleRoute roles={['admin', 'hospital']}>
                <HospitalPortal />
              </RoleRoute>
            }
          />

          <Route
            path="/simulation"
            element={
              <RoleRoute roles={['admin']}>
                <SimulationLab />
              </RoleRoute>
            }
          />

          <Route
            path="/analytics"
            element={
              <RoleRoute roles={['admin']}>
                <Analytics />
              </RoleRoute>
            }
          />

          <Route
            path="/responder"
            element={
              <RoleRoute roles={['responder']}>
                <ResponderDashboard />
              </RoleRoute>
            }
          />

          <Route
            path="*"
            element={<Navigate to={defaultRoute} replace />}
          />
        </Routes>
      </main>

      <StatusBar />
    </div>
  );
}

function Standalone({ children }: { children: ReactNode }) {
  return (
    <main
      data-skin="on"
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        padding: 24,
        background: colors.background,
        color: colors.text,
      }}
    >
      {children}
    </main>
  );
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Navigate to="/" replace />} />
      <Route path="/*" element={<Console />} />
    </Routes>
  );
}

export default App;
