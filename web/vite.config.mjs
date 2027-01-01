import { defineConfig } from 'vite'
import { readFileSync } from 'node:fs'

export default defineConfig({
  base: '/ZariSQL/',
  server: { fs: { allow: ['.', '../artwork/phase02'] } },
  plugins: [
    {
      name: 'bundled-licenses',
      generateBundle() {
        for (const file of ['LICENSE.txt', 'NOTICE.txt']) {
          const source = readFileSync(`node_modules/apache-arrow/${file}`)
          this.emitFile({ type: 'asset', fileName: `arrow-${file}`, source })
        }
        for (const font of ['fraunces', 'dm-sans']) {
          const source = readFileSync(`node_modules/@fontsource-variable/${font}/LICENSE`)
          this.emitFile({ type: 'asset', fileName: `${font}-LICENSE.txt`, source })
        }
      },
    },
  ],
})
