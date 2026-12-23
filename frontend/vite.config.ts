import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  devtools: {
    // Remove this `apply` property to enable devtools for build as well
    apply: 'serve',
  },
  plugins: [react()],
  // "npm run preview" shows the built app. It has its own address, so its offline copy
  // never mixes with "npm run dev".
  preview: { port: 4173, strictPort: true },
})
