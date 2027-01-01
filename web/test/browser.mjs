import { chromium } from 'playwright-core'
import { existsSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'

export const root = 'https://local.test/ZariSQL/'
const assets = new Set(readdirSync('dist/assets').map((name) => 'assets/' + name))
for (const name of ['basic', 'reinforced']) assets.add('lab/' + name + '.png')

export const launch = () =>
  chromium.launch({
    executablePath:
      process.env.CHROMIUM || ['/usr/bin/chromium', '/usr/bin/google-chrome'].find((p) => existsSync(p)),
    args: ['--disable-background-networking', '--disable-component-update', '--no-first-run'],
  })

// Serve only build assets, in memory through Playwright. No HTTP server or DNS.
export async function open(browser, { samples = false, sql = false, width = 1360, height = 880 } = {}) {
  const context = await browser.newContext({
    viewport: { width, height },
    serviceWorkers: 'block',
    acceptDownloads: true,
  })
  const page = await context.newPage()
  const requests = [],
    errors = []
  let ready = false
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text())
  })
  page.on('request', (request) => requests.push(request.url()))
  await context.route('**/*', (route) => {
    const url = route.request().url()
    const path = url.slice(root.length) || 'index.html'
    const initial = !ready && (path === 'index.html' || (assets.has(path) && !path.endsWith('.png')))
    const onDemand = ready && samples && assets.has(path) && path.endsWith('.png')
    const engine =
      ready &&
      sql &&
      assets.has(path) &&
      /^assets\/duckdb-(browser-eh\.worker-.+\.js|eh-.+\.wasm)$/.test(path)
    if (!url.startsWith(root) || !(initial || onDemand || engine)) {
      errors.push('unexpected request: ' + url)
      return route.abort()
    }
    return route.fulfill({ path: resolve('dist', path) })
  })
  await page.goto(root)
  await page.evaluate(() => document.fonts.ready.then(() => true))
  assert.ok(requests.every((url) => !url.endsWith('.png')))
  requests.length = 0
  ready = true
  if (!samples) await context.setOffline(true)
  page.setDefaultTimeout(10000)
  return { context, page, requests, errors }
}
