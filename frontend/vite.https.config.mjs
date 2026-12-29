import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import fs from 'node:fs'

export default defineConfig({
  plugins: [react()],
  server: {
    host: 'localhost',
    port: 5173,
    https: {
      key: fs.readFileSync('C:/Users/Usuario/AppData/Local/Temp/opencode/certs/key.pem'),
      cert: fs.readFileSync('C:/Users/Usuario/AppData/Local/Temp/opencode/certs/cert.pem'),
    },
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})