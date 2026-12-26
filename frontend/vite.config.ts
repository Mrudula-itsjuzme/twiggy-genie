import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/auth': 'http://127.0.0.1:8000',
      '/restaurants': 'http://127.0.0.1:8000',
      '/menu': 'http://127.0.0.1:8000',
      '/dishes': 'http://127.0.0.1:8000',
      '/cart': 'http://127.0.0.1:8000',
      '/checkout': 'http://127.0.0.1:8000',
      '/conversations': 'http://127.0.0.1:8000',
      '/orders': 'http://127.0.0.1:8000',
      '/profile': 'http://127.0.0.1:8000',
      '/users': 'http://127.0.0.1:8000',
      '/chat': 'http://127.0.0.1:8000',
      '/delivery': 'http://127.0.0.1:8000',
      '/pricing': 'http://127.0.0.1:8000',
      '/mcp': 'http://127.0.0.1:8000',
      '/health': 'http://127.0.0.1:8000',
    },
  },
})
