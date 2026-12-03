"""Add the sign-in page to the React app. Run once from the project root:
  python3 patch_frontend.py
All edits are prepared first and written only if every required anchor is found.
Originals are copied to ~/Desktop/frontend_before_login/."""
import os
import re
import shutil
import sys

F = "frontend"
files = {}


def read(p):
    return open(p).read() if os.path.exists(p) else None


def fail(msg):
    sys.exit("Nothing was changed. " + msg)


# ---- 1. client.ts: send the login, stop falling back to mock data on 401/403 ----------------
p = f"{F}/src/api/client.ts"
s = read(p) or fail(f"{p} not found")
if "authHeader" not in s:
    for old in ("import * as mock from './mock';\n",
                "export const isMock = import.meta.env.VITE_USE_MOCK !== 'false';\n"):
        if s.count(old) != 1:
            fail(f"expected one {old.strip()!r} in {p}. Paste the file and I will adjust the patch.")
    old_interceptor = re.search(
        r"api\.interceptors\.request\.use\(\(cfg\) => \{\n\s*const pin = localStorage\.getItem\('emergency_pin'\);.*?\n\}\);\n",
        s, re.S)
    if not old_interceptor:
        fail(f"could not find the old PIN interceptor in {p}. Paste the file and I will adjust the patch.")
    s = s.replace("import * as mock from './mock';\n",
                  "import * as mock from './mock';\nimport { authHeader, expireLogin } from '../auth';\n")
    s = s.replace("export const isMock = import.meta.env.VITE_USE_MOCK !== 'false';\n",
                  "export const isMock = import.meta.env.VITE_USE_MOCK !== 'false';\n\n"
                  "// A refused login or permission must not silently show mock data.\n"
                  "const isAuthError = (err: unknown) =>\n"
                  "  axios.isAxiosError(err) && [401, 403].includes(err.response?.status ?? 0);\n")
    s = s.replace(old_interceptor.group(0), """api.interceptors.request.use((cfg) => {
  const header = authHeader().Authorization;
  if (header) (cfg.headers as any).Authorization = header;
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (axios.isAxiosError(err) && err.response?.status === 401) expireLogin();
    return Promise.reject(err);
  }
);
""")
    s, n = re.subn(r"(\} catch \(err\) \{\n)(\s*console\.warn)", r"\1    if (isAuthError(err)) throw err;\n\2", s)
    print(f"client.ts: {n} fallbacks now rethrow login errors")
    files[p] = s

# ---- 2. main.tsx: wrap the app ---------------------------------------------------------------
for name in ("main.tsx", "main.jsx"):
    p = f"{F}/src/{name}"
    s = read(p)
    if s is not None:
        break
else:
    fail("frontend/src/main.tsx not found. Paste frontend/src/App.tsx and main.tsx.")
if "RequireLogin" not in s:
    if s.count("<App />") != 1:
        fail(f"expected exactly one <App /> in {p}. Paste the file and I will adjust the patch.")
    last = None
    for last in re.finditer(r"""^import\b[^;]*?\bfrom\s+['"][^'"]+['"];?[ \t]*$""", s, re.M):
        pass
    if not last:
        fail(f"no import lines found in {p}.")
    s = s[:last.end()] + "\nimport RequireLogin from './components/RequireLogin'" + s[last.end():]
    s = s.replace("<App />", "<RequireLogin><App /></RequireLogin>")
    files[p] = s

# ---- 3. IncidentExtras.tsx: its fetch calls need the login too (optional) ----------------------
p = f"{F}/src/components/IncidentExtras.tsx"
s = read(p)
if s and "authHeader" not in s:
    old = "const getJson = (path) => fetch(`${API}${path}`).then((r) => (r.ok ? r.json() : Promise.reject(r.status)));"
    anchor = "import { Marker, Polyline, Popup } from 'react-leaflet';\n"
    if s.count(old) == 1 and s.count(anchor) == 1:
        s = s.replace(anchor, anchor + "import { authHeader } from '../auth';\n")
        s = s.replace(old, "const getJson = (path) =>\n  fetch(`${API}${path}`, { headers: authHeader() }).then((r) => (r.ok ? r.json() : Promise.reject(r.status)));")
        files[p] = s
    else:
        print("warning: IncidentExtras.tsx looks edited; its hospital and site-name calls will not send the login.")

# ---- 4. vite.config.ts: stop the dev proxy adding the PIN to every request ---------------------
p = f"{F}/vite.config.ts"
s = read(p)
if s and "dashboardAuth()" in s:
    s2, n = re.subn(r"^[ \t]*headers:\s*dashboardAuth\(\),?[ \t]*\n", "", s, flags=re.M)
    if n:
        files[p] = s2
        print("vite.config.ts: removed the PIN header from the /api proxy")
elif s and re.search(r"Authorization", s):
    print("warning: vite.config.ts adds an Authorization header somewhere. Remove it by hand, or every user "
          "would be logged in as the PIN admin. Paste the file if unsure.")

if not files:
    sys.exit("Everything already patched, nothing to do.")
backup = os.path.expanduser("~/Desktop/frontend_before_login")
os.makedirs(backup, exist_ok=True)
for p, text in files.items():
    shutil.copy(p, os.path.join(backup, p.replace("/", "__")))
    open(p, "w").write(text)
print("patched:", ", ".join(files), f"\nbackups in {backup}")
