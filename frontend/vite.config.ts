import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  base: '/geolem3d/',
  worker: { format: 'es' },
  // o núcleo Python (../backend) é importado como texto pelo worker
  server: { fs: { allow: ['..'] } },
})
