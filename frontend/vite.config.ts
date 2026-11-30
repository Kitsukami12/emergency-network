// @ts-nocheck
import fs from 'node:fs'
import { defineConfig } from 'vite';
import path from 'node:path'

// The backend asks for a login (DASHBOARD_PIN). Add it here, inside the dev server, so the
// browser never prompts and the PIN is never bundled into the page.
function dashboardAuth() {
  try {
    const text = fs.readFileSync(path.resolve(process.cwd(), '..', '.env'), 'utf8')
    const pin = (text.match(/^DASHBOARD_PIN=(.*)$/m)?.[1] ?? '').trim().replace(/^['"]|['"]$/g, '')
    return pin ? { Authorization: 'Basic ' + Buffer.from('x:' + pin).toString('base64') } : {}
  } catch {
    return {}
  }
}



const envText = fs.readFileSync(new URL('../.env', import.meta.url), 'utf8')
const pin = (envText.match(/^DASHBOARD_PIN=(.*)$/m)?.[1] ?? '').trim().replace(/^['"]|['"]$/g, '')
const AUTH = 'Basic ' + Buffer.from('x:' + pin).toString('base64')

export default defineConfig({
  server: {
    proxy: {
      '/api': {
        headers: dashboardAuth(),
  target: 'http://127.0.0.1:8000',
  changeOrigin: true,
  rewrite: (p) => p.replace(/^\/api/, ''),
  headers: { Authorization: AUTH },     // <- new line
},
      },
    },
  },
);
