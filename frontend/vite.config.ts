import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Check both import specifiers and resolved IDs (including dynamic and raw imports).
const privateModule =
  /(^|[/\\])(owner|recharts|tests?|e2e|__fixtures__|test-results|scripts|reports|public)([/\\?]|$)|\.(test|spec)\.[tj]sx?($|\?)/i
function checkModule(id: string) {
  if (privateModule.test(id)) {
    throw Error('Non-public dependency in RoadSense application')
  }
}

export default defineConfig(({ mode }) => ({
  cacheDir: mode === 'verification' ? 'node_modules/.vite-verification' : undefined,
  publicDir: false,
  envDir: false,
  envPrefix: [],
  build: { sourcemap: false, emptyOutDir: true },
  server: {
    fs: {
      strict: true,
      deny: [
        '.env',
        '.env.*',
        '*.{crt,pem,key,pfx,p12}',
        '**/.git/**',
        '**/.local/**',
        '**/{owner,tests,e2e,scripts,reports,public,test-results,playwright-report}/**',
        '**/*.{md,log,map}',
        '**/package*.json',
        '**/*.config.*',
      ],
    },
  },
  plugins: [
    {
      name: 'public-dependencies-only',
      enforce: 'pre',
      resolveId(source, importer) {
        if (importer) checkModule(source)
      },
      load(id) {
        checkModule(id)
      },
      configureServer(server) {
        server.middlewares.use((req, res, next) => {
          let path: string
          try {
            path = decodeURIComponent((req.url ?? '').split('?')[0])
          } catch {
            res.writeHead(400).end()
            return
          }
          if (
            path.startsWith('/dist/') ||
            privateModule.test(path) ||
            /[/\\]recharts[^/\\]*\.js/i.test(path)
          ) {
            res.writeHead(404).end()
            return
          }
          next()
        })
      },
    },
    react(),
    tailwindcss(),
  ],
}))
