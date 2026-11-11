import { existsSync } from 'node:fs'
import { loadEnvFile } from 'node:process'
import { spawn } from 'node:child_process'
import { parseArgs } from 'node:util'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { createPublicGateway } from './public-gateway.mjs'
const inheritedEnvironment = {...process.env}
if (existsSync('.env')) loadEnvFile('.env')
if (process.env.PERF_METRICS === 'true') await import('./runtime-metrics.mjs')
const {values} = parseArgs({options:{port:{type:'string',short:'p'},hostname:{type:'string',short:'H'}}})
const port = Number(values.port || process.env.PORT || 3000)
const hostname = values.hostname || '0.0.0.0'
const upstreamPort = Number(process.env.NEXT_UPSTREAM_PORT || port+1)
if (![port,upstreamPort].every(value => Number.isInteger(value) && value > 0 && value < 65536) || port === upstreamPort) throw new Error('Choose distinct valid public and upstream ports')
const externalUpstream = process.env.PAGE_CACHE_UPSTREAM
let child
const upstream = externalUpstream || `http://127.0.0.1:${upstreamPort}`
const ttlMs = Number(process.env.PAGE_CACHE_TTL_MS ?? 2000)
const gateway = createPublicGateway({upstream,ttlMs})
if (!externalUpstream) {
  if (!existsSync('.next/BUILD_ID')) throw new Error('Run npm run build first')
  // All requests still use the built-in Next server; no custom Next router/server.
  child = spawn(process.execPath,['--import',pathToFileURL(resolve('scripts/runtime-metrics.mjs')).href,resolve('node_modules/next/dist/bin/next'),'start','--hostname','127.0.0.1','--port',String(upstreamPort)],{
    // Next loads its own .env* files in the normal order; gateway config must not
    // promote .env secrets above .env.local or .env.production.local.
    stdio:'inherit',windowsHide:true,env:{...inheritedEnvironment,NODE_ENV:'production',PORT:String(upstreamPort),PERF_METRICS:process.env.PERF_METRICS},
  })
}
let stopping = false
function stop(code = 0) {
  if (stopping) return
  stopping = true
  const deadline = setTimeout(() => { gateway.closeAllConnections(); child?.kill() },10000).unref()
  gateway.close(() => { clearTimeout(deadline); child?.kill(); process.exitCode=code })
  gateway.closeIdleConnections()
  process.exitCode = code
}
child?.on('exit',(code,signal) => {
  if (!stopping) { console.error('Next upstream exited unexpectedly.', {code,signal}); stop(code || 1) }
})
child?.on('error',error => { console.error(`Next startup failed: ${error.message}`); stop(1) })
process.on('SIGINT',() => stop())
process.on('SIGTERM',() => stop())
try {
  // Warm the public document before advertising readiness or accepting load.
  const deadline = Date.now()+90000
  let ready = false
  while (!ready && !stopping && Date.now()<deadline) {
    try {
      const response = await fetch(`${upstream}/`,{signal:AbortSignal.timeout(2000)})
      await response.arrayBuffer()
      ready = response.ok && response.headers.get('x-nextjs-cache') === 'HIT'
    } catch { /* The child is still starting or regenerating its first document. */ }
    if (!ready) await new Promise(resolve => setTimeout(resolve,250))
  }
  if (!ready && !stopping) throw new Error('Production upstream did not warm within 90 seconds')
  if (stopping) stop()
  else {
    gateway.on('error',error => { console.error(error.message); stop(1) })
    gateway.listen(port,hostname,()=>console.log(`Production gateway ready on ${hostname}:${port}; public HTML cache ${ttlMs}ms; Next upstream is loopback-only.`))
  }
} catch(error) { console.error(error.message); stop(1) }
