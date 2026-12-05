/// <reference types="vitest/config" />
import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The .env file lives in the project root (shared with the backend).
  envDir: '..',
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    port: 5173,
    // In development the API runs on Django (port 8000). The app calls /api/... on its own origin,
    // so no CORS setup is needed. Change the target with VITE_PROXY_TARGET if Django runs elsewhere.
    proxy: {
      '/api': process.env.VITE_PROXY_TARGET ?? 'http://localhost:8000',
      '/admin': process.env.VITE_PROXY_TARGET ?? 'http://localhost:8000',
      '/static': process.env.VITE_PROXY_TARGET ?? 'http://localhost:8000',
    },
  },
  build: {
    // Never inline fonts as data: URLs (small ones would be): the production CSP allows fonts from
    // the site itself only ("font-src 'self'").
    assetsInlineLimit: (file) => (/\.(woff2?|ttf|otf)$/.test(file) ? false : undefined),
    // three.js lives in its own lazy chunk (login 3D scene); it is big but never loaded by work screens.
    chunkSizeWarningLimit: 1200,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
})
