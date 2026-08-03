import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    vue(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icons/icon-192.png', 'icons/icon-512.png'],
      manifest: {
        name: 'Baken',
        short_name: 'Baken',
        description: 'Tag the mountains around George. Solve the weekly riddle.',
        theme_color: '#2E4A3B',
        background_color: '#EAEEE3',
        display: 'standalone',
        orientation: 'portrait',
        start_url: '/',
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          {
            src: '/icons/icon-512-maskable.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable',
          },
        ],
      },
    }),
  ],
  server: {
    // architecture.md §10 Phase A — real-device GPS testing goes through a
    // Cloudflare Tunnel (trycloudflare.com), whose forwarded Host header Vite's
    // dev-server DNS-rebinding guard would otherwise reject.
    allowedHosts: ['.trycloudflare.com'],
  },
  test: {
    // tests/e2e/**/*.spec.js are Playwright specs (run via `npm run test:e2e`),
    // not Vitest — exclude them from Vitest's own discovery.
    exclude: ['node_modules/**', 'tests/e2e/**'],
  },
})
