
// src/api/client.ts
import axios from 'axios';
import type {
  Accident,
  Ambulance,
  Hospital,
  RouteResult,
  Notification,
  Severity,
  AccidentStatus,
  Location,
} from './types';
import * as mock from './mock';
import { authHeader, expireLogin } from '../auth';

export const isMock = import.meta.env.VITE_USE_MOCK !== 'false';

const API_BASE = import.meta.env.VITE_API_BASE || '';

export const api = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((cfg) => {
  const header = authHeader().Authorization;
  if (header) (cfg.headers as any).Authorization = header;
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (axios.isAxiosError(err) && err.response?.status === 401) {
      expireLogin();
    }
    return Promise.reject(err);
  }
);

// Adapt backend response shapes to the frontend types.
const adaptHospital = (h: any): Hospital => ({
  ...h,
  location: h.location ?? { lat: h.lat, lon: h.lon },
});

const adaptRoute = (r: any): RouteResult => ({
  ...r,
  coordinates:
    r.coordinates ??
    (r.route ?? []).map(([lat, lon]: number[]) => ({ lat, lon })),
});

const adaptNotification = (n: any): Notification => {
  const p = n.payload ?? {};

  return {
    ...p,
    ...n,
    severity: n.severity ?? p.severity_estimate ?? 'MEDIUM',
    status: n.status === 'NEW' ? 'PENDING' : n.status,
    vehicles:
      n.vehicles ??
      (p.vehicles_involved != null
        ? String(p.vehicles_involved)
        : undefined),
    casualties:
      n.casualties ??
      (p.people_in_scene != null
        ? String(p.people_in_scene)
        : undefined),
  };
};

export const severityColorMap = mock.severityColorMap;
export const ambulanceStatusColorMap = mock.ambulanceStatusColorMap;

// Fetch Accidents
export const fetchAccidents = async (): Promise<Accident[]> => {
  if (isMock) return mock.fetchAccidents();

  const res = await api.get<Accident[]>('/accidents');
  return res.data;
};

// Fetch Ambulances
export const fetchAmbulances = async (): Promise<Ambulance[]> => {
  if (isMock) return mock.fetchAmbulances();

  const res = await api.get<Ambulance[]>('/ambulances');
  return res.data;
};

// Fetch Hospitals
export const fetchHospitals = async (): Promise<Hospital[]> => {
  if (isMock) return mock.fetchHospitals();

  const res = await api.get<any[]>('/hospitals');
  return res.data.map(adaptHospital);
};

// Fetch Notifications
export const fetchNotifications = async (
  hospitalId?: string
): Promise<Notification[]> => {
  if (isMock) return mock.fetchNotifications(hospitalId);

  const res = await api.get<any[]>('/notifications', {
    params: { hospital_id: hospitalId },
  });

  return res.data.map(adaptNotification);
};

// Fetch Route
export const fetchRoute = async (
  from: Location,
  to: Location
): Promise<RouteResult> => {
  if (isMock) return mock.fetchRoute(from, to);

  const res = await api.get<RouteResult>('/route', {
    params: {
      from_lat: from.lat,
      from_lon: from.lon,
      to_lat: to.lat,
      to_lon: to.lon,
    },
  });

  return adaptRoute(res.data);
};

// Patch Accident Status
export const patchAccidentStatus = async (
  id: string,
  newStatus: AccidentStatus
): Promise<Accident> => {
  if (isMock) return mock.patchAccidentStatus(id, newStatus);

  const res = await api.patch<Accident>(`/accidents/${id}/status`, {
    new_status: newStatus,
  });

  return res.data;
};

// Advance Accident
export const advanceAccident = async (id: string): Promise<Accident> => {
  if (isMock) return mock.advanceAccident(id);

  const res = await api.post<Accident>(`/accidents/${id}/advance`);
  return res.data;
};

// Dispatch Strategy
export const dispatch = async (strategy: string = 'hungarian') => {
  if (isMock) return mock.dispatch(strategy);

  const res = await api.post('/dispatch', null, {
    params: { strategy },
  });

  return res.data;
};

// Update Notification Status
export const updateNotificationStatus = async (
  nid: string,
  status: 'PENDING' | 'ACKNOWLEDGED' | 'ACCEPTED' | 'DECLINED'
) => {
  if (isMock) return mock.updateNotificationStatus(nid, status);

  const res = await api.post(`/notifications/${nid}/status`, { status });
  return res.data;
};

// Verify Incident
export const verifyIncident = async (id: string): Promise<Accident> => {
  if (isMock) return mock.verifyIncident(id);

  const res = await api.patch<Accident>(`/accidents/${id}/status`, {
    new_status: 'AWAITING_AMBULANCE',
  });

  return res.data;
};

// Override Severity (mock-only)
export const overrideSeverity = async (
  id: string,
  newSeverity: Severity
): Promise<Accident> => {
  if (!isMock) {
    throw new Error(
      'Severity override is not available in the live backend.'
    );
  }

  return mock.overrideSeverity(id, newSeverity);
};

// Reassign Ambulance (mock-only)
export const reassignAmbulance = async (
  accidentId: string,
  newAmbId: string
): Promise<Accident> => {
  if (!isMock) {
    throw new Error(
      'Ambulance reassignment is not available in the live backend.'
    );
  }

  return mock.reassignAmbulance(accidentId, newAmbId);
};

// Cancel Accident
export const cancelAccident = async (id: string): Promise<Accident> => {
  if (isMock) return mock.cancelAccident(id);

  const res = await api.patch<Accident>(`/accidents/${id}/status`, {
    new_status: 'CANCELLED',
  });

  return res.data;
};

// Camera & Detection Functions (mock-only)
export const fetchCameraFeeds = mock.fetchCameraFeeds;
export const fetchVerificationQueue = mock.fetchVerificationQueue;
export const confirmVerificationItem = mock.confirmVerificationItem;
export const dismissVerificationItem = mock.dismissVerificationItem;
export const uploadCCTVClip = mock.uploadCCTVClip;
