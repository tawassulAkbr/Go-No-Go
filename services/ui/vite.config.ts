import { defineConfig } from 'vite'

export default defineConfig({
  server: { proxy: { '/api': { target: 'http://localhost:8101', rewrite: (path) => path.replace(/^\/api/, '') } } },
  preview: { proxy: { '/api': { target: 'http://localhost:8101', rewrite: (path) => path.replace(/^\/api/, '') } } },
  test: { environment: 'jsdom', environmentOptions: { jsdom: { url: 'http://localhost' } }, setupFiles: ['./src/testSetup.ts'] },
})
