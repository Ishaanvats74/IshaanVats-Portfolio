import { existsSync } from 'node:fs'
import { loadEnvFile } from 'node:process'
import { spawn } from 'node:child_process'
import { parseArgs } from 'node:util'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { availableParallelism } from 'node:os'
import cluster from 'node:cluster'
import { createPublicGateway } from './public-gateway.mjs'

/*
 * Self-hosted production entry.
 *
 * primary  - starts one loopback-only Next.js server, waits until it serves a
 *            cached page, then forks GATEWAY_WORKERS gateway processes.
 * workers  - each runs the public HTML cache gateway on the same public port
 *            (node:cluster shares the socket), so cached pages are served from
 *            every CPU core. A CMS write seen by any worker is broadcast so all
 *            workers drop their cached pages at once.
 */
const inheritedEnvironment = { ...process.env }
if (existsSync('.env')) loadEnvFile('.env')
if (process.env.PERF_METRICS === 'true') await import('./runtime-metrics.mjs')
const { values } = parseArgs({ options: { port: { type: 'string', short: 'p' }, hostname: { type: 'string', short: 'H' } } })
const port = Number(values.port || process.env.PORT || 3000)
const hostname = values.hostname || '0.0.0.0'
const upstreamPort = Number(process.env.NEXT_UPSTREAM_PORT || port + 1)
if (![port, upstreamPort].every(value => Number.isInteger(value) && value > 0 && value < 65536) || port === upstreamPort) throw new Error('Choose distinct valid public and upstream ports')
const externalUpstream = process.env.PAGE_CACHE_UPSTREAM
const upstream = externalUpstream || `http://127.0.0.1:${upstreamPort}`
const ttlMs = Number(process.env.PAGE_CACHE_TTL_MS ?? 2000)
// Leave one core for the Next.js server itself.
const defaultWorkers = Math.max(1, Math.min(8, availableParallelism() - 1))
const workers = Number(process.env.GATEWAY_WORKERS || defaultWorkers)
if (!Number.isInteger(workers) || workers < 1 || workers > 64) throw new Error('GATEWAY_WORKERS must be an integer from 1 to 64')

if (cluster.isPrimary) await runPrimary()
else runWorker()

async function runPrimary() {
  let child
  if (!externalUpstream) {
    if (!existsSync('.next/BUILD_ID')) throw new Error('Run npm run build first')
    // All requests still use the built-in Next server; no custom Next router/server.
    child = spawn(process.execPath, ['--import', pathToFileURL(resolve('scripts/runtime-metrics.mjs')).href, resolve('node_modules/next/dist/bin/next'), 'start', '--hostname', '127.0.0.1', '--port', String(upstreamPort)], {
      // Next loads its own .env* files in the normal order; gateway config must not
      // promote .env secrets above .env.local or .env.production.local.
      stdio: 'inherit', windowsHide: true, env: { ...inheritedEnvironment, NODE_ENV: 'production', PORT: String(upstreamPort), PERF_METRICS: process.env.PERF_METRICS },
    })
  }
  let stopping = false
  const stop = (code = 0) => {
    if (stopping) return
    stopping = true
    process.exitCode = code
    for (const worker of Object.values(cluster.workers || {})) worker?.send({ type: 'stop' })
    const deadline = setTimeout(() => { for (const worker of Object.values(cluster.workers || {})) worker?.kill(); child?.kill() }, 10000)
    deadline.unref()
    cluster.disconnect(() => { clearTimeout(deadline); child?.kill() })
    if (!Object.keys(cluster.workers || {}).length) child?.kill()
  }
  child?.on('exit', (code, signal) => {
    if (!stopping) { console.error('Next upstream exited unexpectedly.', { code, signal }); stop(code || 1) }
  })
  child?.on('error', error => { console.error(`Next startup failed: ${error.message}`); stop(1) })
  process.on('SIGINT', () => stop())
  process.on('SIGTERM', () => stop())

  // Warm the public document before advertising readiness or accepting load.
  const deadline = Date.now() + 90000
  let ready = false
  while (!ready && !stopping && Date.now() < deadline) {
    try {
      const response = await fetch(`${upstream}/`, { signal: AbortSignal.timeout(2000) })
      await response.arrayBuffer()
      ready = response.ok && response.headers.get('x-nextjs-cache') === 'HIT'
    } catch { /* The child is still starting or regenerating its first document. */ }
    if (!ready) await new Promise(done => setTimeout(done, 250))
  }
  if (stopping) return
  if (!ready) { console.error('Production upstream did not warm within 90 seconds'); stop(1); return }

  let listening = 0
  const fork = () => {
    const worker = cluster.fork({ GATEWAY_WORKER: '1' })
    worker.on('message', message => {
      // One worker saw a successful CMS write: every other worker drops its pages too.
      if (message?.type === 'invalidate') for (const other of Object.values(cluster.workers || {})) if (other && other !== worker) other.send({ type: 'invalidate' })
      if (message?.type === 'listening' && ++listening === workers) console.log(`Production gateway ready on ${hostname}:${port} with ${workers} workers; public HTML cache ${ttlMs}ms; Next upstream is loopback-only.`)
    })
  }
  for (let i = 0; i < workers; i++) fork()
  // Replace a crashed worker so capacity recovers on its own.
  cluster.on('exit', (worker, code, signal) => {
    if (stopping) return
    console.error(`Gateway worker ${worker.process.pid} exited (${signal || code}); starting a replacement.`)
    fork()
  })
}

function runWorker() {
  const gateway = createPublicGateway({ upstream, ttlMs, onWrite: () => process.send?.({ type: 'invalidate' }) })
  gateway.on('error', error => { console.error(error.message); process.exit(1) })
  process.on('message', message => {
    if (message?.type === 'invalidate') gateway.invalidate()
    if (message?.type === 'stop') {
      gateway.close(() => process.exit(0))
      gateway.closeIdleConnections()
      setTimeout(() => { gateway.closeAllConnections(); process.exit(0) }, 10000).unref()
    }
  })
  gateway.listen(port, hostname, () => process.send?.({ type: 'listening' }))
}
