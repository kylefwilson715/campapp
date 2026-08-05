import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The proxy forwards any request starting with /api to the Flask backend
// running on port 5001. This means the React code can just call
// fetch('/api/search?...') without worrying about ports or CORS.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:5001',
        changeOrigin: true,
      },
    },
  },
})
