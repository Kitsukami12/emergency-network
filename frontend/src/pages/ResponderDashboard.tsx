
import { useQuery } from '@tanstack/react-query';
import { fetchAccidents, fetchAmbulances } from '../api/client';
import { getMe } from '../auth';
import type { Accident, Ambulance } from '../api/types';
import { colors } from '../theme';

const activeStatuses = ['AMBULANCE_ASSIGNED', 'EN_ROUTE', 'ARRIVED'];

const panel: React.CSSProperties = {
  background: colors.panel,
  border: `1px solid ${colors.border}`,
  borderRadius: 10,
  padding: 20,
};

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div style={{ color: colors.muted, fontSize: 12, marginBottom: 6 }}>{label}</div>
      <div style={{ color: colors.text, fontSize: 16, fontWeight: 600 }}>{value}</div>
    </div>
  );
}

export default function ResponderDashboard() {
  const me = getMe();
  const ambulanceId = me?.ambulance_id;

  const { data: accidents = [], isLoading: loadingAccidents, isError: accidentError } =
    useQuery<Accident[]>({
      queryKey: ['responder-accidents'],
      queryFn: fetchAccidents,
      enabled: !!ambulanceId,
    });

  const { data: ambulances = [], isLoading: loadingAmbulances, isError: ambulanceError } =
    useQuery<Ambulance[]>({
      queryKey: ['responder-ambulances'],
      queryFn: fetchAmbulances,
      enabled: !!ambulanceId,
    });

  const ambulance = ambulances.find(a => a.ambulance_id === ambulanceId);

  const incident = accidents.find(
    a => a.assigned_ambulance_id === ambulanceId &&
      activeStatuses.includes(a.status)
  );

  if (!ambulanceId) {
    return (
      <div style={panel}>
        <h2 style={{ color: colors.text, fontSize: 20, fontWeight: 700 }}>
          Ambulance not linked
        </h2>
        <p style={{ color: colors.muted, marginTop: 8 }}>
          Your account has not been linked to an ambulance. Please contact the administrator.
        </p>
      </div>
    );
  }

  if (loadingAccidents || loadingAmbulances) {
    return <p style={{ color: colors.muted }}>Loading your assignments...</p>;
  }

  if (accidentError || ambulanceError) {
    return <p style={{ color: colors.critical }}>Unable to load your assignment details. Please refresh or contact the administrator.</p>;
  }

  return (
    <div style={{ maxWidth: 1100, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div>
        <div style={{ color: colors.muted, fontSize: 12, letterSpacing: 1 }}>
          RESPONDER WORKSPACE
        </div>
        <h1 style={{ color: colors.text, fontSize: 26, fontWeight: 700, marginTop: 6 }}>
          Welcome, {me?.name}
        </h1>
        <p style={{ color: colors.muted, marginTop: 4 }}>
          Your assigned ambulance and incident information
        </p>
      </div>

      <section style={panel}>
        <h2 style={{ color: colors.text, fontSize: 18, fontWeight: 700, marginBottom: 18 }}>
          My Ambulance
        </h2>

        {ambulance ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 20 }}>
            <Info label="Ambulance ID" value={ambulance.ambulance_id} />
            <Info label="Base" value={ambulance.base_name || '—'} />
            <Info label="Type" value={ambulance.type || '—'} />
            <Info label="Current Status" value={ambulance.status || '—'} />
            <Info label="Paramedic" value={ambulance.paramedic || '—'} />
          </div>
        ) : (
          <p style={{ color: colors.muted }}>Ambulance details are currently unavailable.</p>
        )}
      </section>

      <section style={panel}>
        <h2 style={{ color: colors.text, fontSize: 18, fontWeight: 700, marginBottom: 18 }}>
          My Assigned Incident
        </h2>

        {incident ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 20 }}>
            <Info label="Incident ID" value={incident.accident_id} />
            <Info label="Severity" value={incident.severity} />
            <Info label="Incident Status" value={incident.status.replaceAll('_', ' ')} />
            <Info label="Location" value={incident.location_name || 'Location coordinates available'} />
            <Info label="Reported At" value={new Date(incident.reported_at).toLocaleString()} />
          </div>
        ) : (
          <p style={{ color: colors.muted }}>
            No active incident is currently assigned to your ambulance.
          </p>
        )}
      </section>
    </div>
  );
}
