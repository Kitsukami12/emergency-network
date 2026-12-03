// Login state for the React app. Credentials stay in sessionStorage (cleared when the tab closes)
// and are sent as HTTP Basic, which is what the backend's role logins use.
const API = import.meta.env.VITE_API_BASE || '';
const CREDS = 'emergency_auth';
const ME = 'emergency_me';

export type Me = {
  name: string;
  role: 'admin' | 'responder' | 'hospital';
  hospital_id: string | null;
  hospital: string | null;
  ambulance_id: string | null;
};

export const authHeader = (): Record<string, string> => {
  const c = sessionStorage.getItem(CREDS);
  return c ? { Authorization: 'Basic ' + c } : {};
};

export const getMe = (): Me | null => {
  try {
    return JSON.parse(sessionStorage.getItem(ME) || 'null');
  } catch {
    return null;
  }
};

export async function login(username: string, password: string): Promise<Me> {
  const token = btoa(unescape(encodeURIComponent(`${username.trim()}:${password}`)));
  let res: Response;
  try {
    res = await fetch(`${API}/auth/me`, { headers: { Authorization: 'Basic ' + token } });
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running.');
  }
  if (res.status === 401) throw new Error('Wrong username or password.');
  if (!res.ok) throw new Error(`Sign-in failed (error ${res.status}).`);
  const me: Me = await res.json();
  sessionStorage.setItem(CREDS, token);
  sessionStorage.setItem(ME, JSON.stringify(me));
  return me;
}

export function logout() {
  sessionStorage.removeItem(CREDS);
  sessionStorage.removeItem(ME);
  window.location.assign('/');
}

// Called when the backend says 401 on a logged-in session (changed password, removed login).
export function expireLogin() {
  if (!sessionStorage.getItem(CREDS)) return;
  sessionStorage.removeItem(CREDS);
  sessionStorage.removeItem(ME);
  window.dispatchEvent(new Event('auth:expired'));
}
