import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Фронтенд обращается к Django через прокси, поэтому cookie-сессия и CSRF
// работают как при одном источнике (same-origin).
export default defineConfig({
  plugins: [react()],
  server: {
    // Losebet живёт на 5174, чтобы не конфликтовать с HelpDesk (он на 5173).
    port: 5174,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: false,
      },
    },
  },
})
