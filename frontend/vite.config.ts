import fs from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

const httpsKeyPath =
  process.env.VITE_HTTPS_KEY || 'C:/Users/Usuario/AppData/Local/Temp/opencode/certs/key.pem'
const httpsCertPath =
  process.env.VITE_HTTPS_CERT || 'C:/Users/Usuario/AppData/Local/Temp/opencode/certs/cert.pem'
const https =
  fs.existsSync(httpsKeyPath) && fs.existsSync(httpsCertPath)
    ? { key: fs.readFileSync(httpsKeyPath), cert: fs.readFileSync(httpsCertPath) }
    : undefined

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      injectRegister: null,
      devOptions: {
        enabled: false,
      },
      includeAssets: [
        'favicon.svg',
        'orathum-mark.svg',
        'guardian.png',
        'guardian.webp',
        'guardian.avif',
        'guardian-square.png',
        'guardian-square.webp',
        'guardian-square.avif',
        'robots.txt',
      ],
      manifest: {
        name: 'ORATHUM',
        short_name: 'ORATHUM',
        description: 'Cada señal guarda una historia. Lecturas simbólicas personalizadas con IA.',
        theme_color: '#E8E0D0',
        background_color: '#E8E0D0',
        display: 'standalone',
        orientation: 'portrait',
        lang: 'es',
        scope: '/',
        start_url: '/',
        icons: [
          {
            src: 'pwa-192x192.png',
            sizes: '192x192',
            type: 'image/png'
          },
          {
            src: 'pwa-512x512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'any maskable'
          }
        ]
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg,json,webp,avif}'],
        maximumFileSizeToCacheInBytes: 5 * 1024 * 1024,
        navigateFallbackDenylist: [/^\/api\//],
      }
    })
  ],
  server: {
    host: 'localhost',
    port: 5173,
    https,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
