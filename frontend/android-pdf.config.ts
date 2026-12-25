import { defineConfig } from 'vite'

export default defineConfig({
  publicDir: false,
  esbuild: { jsx: "automatic" },
  build: { rollupOptions: { input: ['android-pdf.html','android-books.html'] } },
})
