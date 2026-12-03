
import { useEffect, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  fetchHospitals,
  fetchNotifications,
  updateNotificationStatus,
} from '../api/client';
import type { Severity } from '../api/types';
import { getMe } from '../auth';
import { colors } from '../theme';

export default function HospitalPortal() {
  const queryClient = useQueryClient();
  const me = getMe();
  const isHospitalUser = me?.role === 'hospital';

  const {
    data: hospitals = [],
    isLoading: hLoading,
    isError: hError,
  } = useQuery({
    queryKey: ['hospitals'],
    queryFn: fetchHospitals,
  });

  const [selectedHospital, setSelectedHospital] = useState<string | null>(null);

  useEffect(() => {
    if (!hospitals.length) return;

    if (isHospitalUser) {
      setSelectedHospital(hospitals[0].hospital_id);
    } else if (!selectedHospital) {
      setSelectedHospital(hospitals[0].hospital_id);
    }
  }, [hospitals, isHospitalUser, selectedHospital]);

  const {
    data: notifications = [],
    isLoading: nLoading,
    isError: nError,
  } = useQuery({
    queryKey: ['notifications', selectedHospital],
    queryFn: () => fetchNotifications(selectedHospital ?? undefined),
    enabled: !!selectedHospital,
  });

  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: ['notifications'] });

  const ackMutation = useMutation({
    mutationFn: (id: string) => updateNotificationStatus(id, 'ACKNOWLEDGED'),
    onSuccess: refresh,
  });

  const acceptMutation = useMutation({
    mutationFn: (id: string) => updateNotificationStatus(id, 'ACCEPTED'),
    onSuccess: refresh,
  });

  const statusColor = (severity: Severity) => {
    switch (severity) {
      case 'LOW': return colors.low;
      case 'MEDIUM': return colors.medium;
      case 'HIGH': return colors.high;
      case 'CRITICAL': return colors.critical;
      default: return colors.border;
    }
  };

  const busy = ackMutation.isPending || acceptMutation.isPending;

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h2 className="text-2xl" style={{ color: colors.accent }}>
          Hospital Portal
        </h2>
        <p className="text-sm mt-1" style={{ color: colors.muted }}>
          {isHospitalUser
            ? `Notifications for ${me?.hospital || 'your hospital'}`
            : 'Manage incoming hospital notifications'}
        </p>
      </div>

      {!isHospitalUser && (
        <section className="border border-border rounded bg-panel p-3">
          <h3 className="font-semibold mb-2" style={{ color: colors.accent }}>
            Select Hospital
          </h3>

          {hLoading ? (
            <p className="text-gray-400">Loading hospitals...</p>
          ) : hError ? (
            <p className="text-red-400">Could not load hospitals.</p>
          ) : (
            <select
              className="w-full p-2 rounded bg-background text-white"
              value={selectedHospital ?? ''}
              onChange={(e) => setSelectedHospital(e.target.value || null)}
            >
              <option value="">-- Choose hospital --</option>
              {hospitals.map((h) => (
                <option key={h.hospital_id} value={h.hospital_id}>
                  {h.name}
                </option>
              ))}
            </select>
          )}
        </section>
      )}

      <section className="border border-border rounded bg-panel p-3">
        <h3 className="font-semibold mb-3" style={{ color: colors.accent }}>
          Incoming Notifications
        </h3>

        {nLoading ? (
          <p className="text-gray-400">Loading notifications...</p>
        ) : nError ? (
          <p className="text-red-400">
            Could not load notifications. Check your backend connection.
          </p>
        ) : !selectedHospital ? (
          <p className="text-gray-400">Select a hospital to continue.</p>
        ) : notifications.length === 0 ? (
          <p className="text-gray-400">No notifications available.</p>
        ) : (
          <ul className="space-y-3">
            {notifications.map((n) => (
              <li
                key={n.notification_id}
                className="p-3 rounded"
                style={{ backgroundColor: statusColor(n.severity) + '20' }}
              >
                <div className="flex flex-wrap justify-between gap-2">
                  <strong style={{ color: colors.text }}>
                    {n.accident_id}
                  </strong>
                  <span style={{ color: statusColor(n.severity) }}>
                    {n.severity}
                  </span>
                </div>

                <p className="text-sm mt-1" style={{ color: colors.muted }}>
                  Status: {n.status}
                </p>

                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    disabled={busy || n.status !== 'PENDING'}
                    className="px-3 py-1 rounded bg-low text-black disabled:opacity-40"
                    onClick={() => ackMutation.mutate(n.notification_id)}
                  >
                    Acknowledge
                  </button>

                  <button
                    disabled={busy || !['PENDING', 'ACKNOWLEDGED'].includes(n.status)}
                    className="px-3 py-1 rounded bg-accent text-black disabled:opacity-40"
                    onClick={() => acceptMutation.mutate(n.notification_id)}
                  >
                    Prepare Bay
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}

        {(ackMutation.isError || acceptMutation.isError) && (
          <p className="text-red-400 text-sm mt-3">
            Could not update notification status. Please try again.
          </p>
        )}
      </section>
    </div>
  );
}
