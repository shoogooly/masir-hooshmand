import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

const apkName = 'downloads/Mahyaad-1.10.apk'
const apkDigest = '9323360ea36aae5c5176e1e1ef478c12e48b4d016c53f5142d7c6cbd21ef898e'

// Assemble the original signed file at build time. Keep both parts out of the public directory.
function androidDownload(): Plugin {
  const bundle = () => {
    const apk = Buffer.concat([0, 1].map(part =>
      readFileSync(new URL(`./mobile-assets/Mahyaad-1.10.apk.part${part}`, import.meta.url))))
    if (createHash('sha256').update(apk).digest('hex') !== apkDigest) {
      throw new Error('Mahyaad 1.10 APK failed its checksum')
    }
    return apk
  }

  return {
    name: 'mahyaad-android-download',
    generateBundle() {
      this.emitFile({ type: 'asset', fileName: apkName, source: bundle() })
    },
    configureServer(server) {
      server.middlewares.use('/' + apkName, (request, response, next) => {
        if (request.method !== 'GET' && request.method !== 'HEAD') return next()
        const apk = bundle()
        response.setHeader('Content-Type', 'application/vnd.android.package-archive')
        response.setHeader('Content-Disposition', 'attachment; filename="Mahyaad-1.10.apk"')
        response.setHeader('Content-Length', apk.length)
        response.end(request.method === 'HEAD' ? undefined : apk)
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), androidDownload()],
  server: { port: 5173, proxy: { '/api': 'http://localhost:8000' } },
  preview: { port: 5173, proxy: { '/api': 'http://localhost:8000' } },
})
