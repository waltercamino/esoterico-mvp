import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      injectRegister: null,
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
        theme_color: '#090F13',
        background_color: '#090F13',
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
        globPatterns: ['**/*.{js,css,html,ico,png,svg,json,webp,avif}']
      }
    })
  ],
  server: {
    port: 5173,
  },
})
