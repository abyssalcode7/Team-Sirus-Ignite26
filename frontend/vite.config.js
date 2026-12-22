import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: 'charts', test: /node_modules[\\/](recharts|d3-[^\\/]+)/, priority: 10, maxSize: 450 * 1024 },
            { name: 'vendor', test: /node_modules[\\/]/, maxSize: 450 * 1024 },
          ],
        },
      },
    },
  },
})
