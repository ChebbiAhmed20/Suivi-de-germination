import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// npm run dev: the page comes from Vite, the data from server.py on port 8000.
const api = ['/orders', '/species', '/photos', '/round', '/passes', '/readings', '/live', '/days', '/summary', '/scans', '/reports', '/notes', '/logs']

export default defineConfig({
  plugins: [react()],
  build: { assetsDir: 'site', assetsInlineLimit: 0 },
  server: { proxy: Object.fromEntries(api.map(path => [path, 'http://127.0.0.1:8000'])) },
})
