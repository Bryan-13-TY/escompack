import { defineConfig } from 'vite'
import react, { reactCompilerPreset } from '@vitejs/plugin-react'
import babel from '@rolldown/plugin-babel'
import tailwindcss from '@tailwindcss/vite';
import path from 'node:path';

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    babel({ presets: [reactCompilerPreset()] }),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      // Permite importar con "@/components/..." en lugar de rutas relativas.
      '@': path.resolve(__dirname, './src'),
      '@assets': path.resolve(__dirname, './src/assets'),
      '@components': path.resolve(__dirname, './src/components'),
      '@pages': path.resolve(__dirname, './src/pages'),
      '@constants': path.resolve(__dirname, './src/constants.js'),
    },
  },
  server: {
    host: '0.0.0.0', // Permite que Docker exponga el puerto 5173
    port: 5173,
    watch: {
      usePolling: true, // Forzar a Vite a revisar cambios periódicamente
      interval: 100, // Revisa cada 100 ms
    },
    proxy: {
      // En Docker el backend es `backend`; en local, API_PROXY_TARGET.
      '/api': {
        target: process.env.API_PROXY_TARGET ?? 'http://backend:8000',
        changeOrigin: true,
      },
    },
  },
})
