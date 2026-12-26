import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    // Запити до API йдуть на бекенд, тому CORS не потрібен.
    proxy: { '/api': process.env.BACKEND_URL ?? 'http://localhost:8000' },
  },
})
