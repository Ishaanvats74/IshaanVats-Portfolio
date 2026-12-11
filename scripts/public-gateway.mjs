import http from 'node:http'
import { gzip } from 'node:zlib'
import { promisify } from 'node:util'
const compress = promisify(gzip)
const pages = new Set(['/', '/projects', '/certificates', '/activities', '/hackathons', '/events', '/experience', '/resume', '/writing', '/about'])
const variants = ['rsc','next-router-state-tree','next-router-prefetch','next-router-segment-prefetch','next-url','x-middleware-prefetch']
const allowedVary = new Set(['accept-encoding', ...variants])
const hop = new Set(['connection','keep-alive','proxy-authenticate','proxy-authorization','proxy-connection','te','trailer','transfer-encoding','upgrade'])
function headersWithoutHop(headers) {
  const omit = new Set([...hop, ...String(headers.connection || '').toLowerCase().split(',').map(s => s.trim())])
  return Object.fromEntries(Object.entries(headers).filter(([key]) => !omit.has(key.toLowerCase())))
}
export function canCacheRequest(request) {
  if (!request.url?.startsWith('/') || request.url.startsWith('//') || request.url.includes('\\')) return false
  if (request.method !== 'GET' || request.headers.cookie || request.headers.authorization) return false
  if (variants.some(header => request.headers[header] !== undefined)) return false
  if (request.headers.range || Object.keys(request.headers).some(name=>name.startsWith('if-'))) return false
  if (/no-cache|no-store|max-age=0/i.test(request.headers['cache-control'] || '') || request.headers.pragma) return false
  try {
    const url = new URL(request.url, 'http://gateway.invalid')
    return !url.search && pages.has(url.pathname)
  } catch { return false }
}
function originFreshness(headers) {
  const policy = String(headers['cache-control'] || '')
  const shared = policy.match(/\bs-maxage=(\d+)/i)
  const local = /\bpublic\b/i.test(policy) && policy.match(/\bmax-age=(\d+)/i)
  return Number(shared?.[1] ?? (local && local[1]) ?? 0)
}
function canStore(response) {
  const headers = response.headers
  const cache = String(headers['cache-control'] || '')
  if (response.statusCode !== 200 || headers['set-cookie'] || !String(headers['content-type']).includes('text/html')) return false
  if (/private|no-store|no-cache/i.test(cache) || originFreshness(headers) <= 0) return false
  if (String(headers.vary || '').split(',').some(value => value.trim() && !allowedVary.has(value.trim().toLowerCase()))) return false
  return !headers['content-encoding'] || headers['content-encoding'] === 'identity'
}
function acceptsGzip(value = '') {
  const weights = new Map(value.split(',').map(part => {
    const [name, ...options] = part.trim().toLowerCase().split(';')
    const q = options.find(option => option.trim().startsWith('q='))
    return [name, q ? Number(q.trim().slice(2)) : 1]
  }))
  return (weights.get('gzip') ?? weights.get('*') ?? 0) > 0
}

/** Only anonymous, query-free HTML documents are cached. Next remains the authority. */
export function createPublicGateway({ upstream, ttlMs = 2000, maxBytes = 16*1024*1024, maxEntries = 32, timeoutMs = 300000, onWrite = () => {} }) {
  const origin = new URL(upstream)
  if (origin.protocol !== 'http:' || !['127.0.0.1','localhost','[::1]'].includes(origin.hostname) || origin.username || origin.password || origin.search || origin.pathname !== '/') throw new Error('Gateway upstream must be an HTTP loopback origin')
  if (!Number.isInteger(ttlMs) || ttlMs < 0 || ttlMs > 5000 || !Number.isInteger(maxBytes) || maxBytes < 1 || !Number.isInteger(maxEntries) || maxEntries < 1) throw new Error('Invalid bounded cache settings')
  const agent = new http.Agent({ keepAlive: true, maxSockets: 64, maxFreeSockets: 16 })
  const cache = new Map(), pending = new Map()
  let bytes = 0, generation = 0
  const invalidate = () => { generation++; cache.clear(); pending.clear(); bytes = 0 }
  function remember(key, entry) {
    if (entry.size > maxBytes) return
    while (cache.size && (bytes + entry.size > maxBytes || cache.size >= maxEntries)) {
      const oldest = cache.keys().next().value
      bytes -= cache.get(oldest).size; cache.delete(oldest)
    }
    cache.set(key,entry); bytes += entry.size
  }
  const forwardHeaders = request => ({ ...headersWithoutHop(request.headers), 'x-forwarded-host': request.headers.host || origin.host, 'x-forwarded-for': request.socket.remoteAddress || '' })
  async function fill(request, key) {
    const started = generation
    const result = await new Promise((resolve, reject) => {
      const outgoing = http.request(new URL(request.url, origin), {
        headers: {host:request.headers.host || origin.host, accept:'text/html', 'accept-encoding':'identity'}, agent,
        signal: AbortSignal.timeout(Math.min(timeoutMs,15000)),
      }, response => {
        response.on('error', reject)
        if (!canStore(response)) { response.resume(); resolve(null); return }
        const chunks = []; let size = 0
        response.on('data', chunk => {
          size += chunk.length
          if (size > Math.min(maxBytes, 1024*1024)) { response.destroy(); resolve(null) }
          else chunks.push(chunk)
        })
        response.on('end', () => resolve({headers:headersWithoutHop(response.headers),body:Buffer.concat(chunks)}))
      })
      outgoing.on('error', reject); outgoing.end()
    })
    if (!result) return null
    const encoded = await compress(result.body)
    const effectiveTTL = Math.min(ttlMs,originFreshness(result.headers)*1000)
    const entry = { ...result, encoded, sharedTTL:Math.floor(effectiveTTL/1000), expires: Date.now()+effectiveTTL, size: result.body.length+encoded.length }
    if (started !== generation) return null // A CMS write finished while this read was in flight.
    remember(key,entry)
    return entry
  }
  function proxy(request, response) {
    const outgoing = http.request(new URL(request.url, origin), {method:request.method,headers:forwardHeaders(request),agent,signal:AbortSignal.timeout(timeoutMs)}, result => {
      response.writeHead(result.statusCode || 502, {...headersWithoutHop(result.headers),'x-portfolio-cache':'BYPASS'})
      const mutation = !['GET','HEAD','OPTIONS'].includes(request.method) && (request.url.startsWith('/api/') || request.url.startsWith('/admin'))
      result.on('end', () => { if (mutation && result.statusCode >= 200 && result.statusCode < 400) { invalidate(); onWrite() } })
      result.on('error', () => response.destroy())
      result.pipe(response)
    })
    outgoing.on('error', () => {
      if (response.destroyed) return
      if (response.headersSent) { response.destroy(); return }
      response.writeHead(502, {'content-type':'text/plain','cache-control':'no-store'})
      response.end('Upstream temporarily unavailable')
    })
    request.on('aborted', () => outgoing.destroy())
    request.on('error', () => outgoing.destroy())
    response.on('close', () => { if (!response.writableFinished) outgoing.destroy() })
    request.pipe(outgoing)
  }
  const server = http.createServer(async (request,response) => {
    // Do not act as an open forward proxy or let an absolute URL replace the upstream.
    if (!request.url?.startsWith('/') || request.url.startsWith('//') || request.url.includes('\\')) { response.writeHead(400); response.end(); return }
    if (!ttlMs || !canCacheRequest(request)) { proxy(request,response); return }
    try {
      const key = `${request.headers.host || ''}${request.url}`
      let entry = cache.get(key), state = 'HIT'
      if (entry && entry.expires <= Date.now()) { bytes -= entry.size; cache.delete(key); entry = undefined }
      if (!entry) {
        let task = pending.get(key)
        state = task ? 'COALESCED' : 'MISS'
        if (!task && pending.size >= maxEntries) {
          response.writeHead(503, {'retry-after':'1','cache-control':'no-store'}); response.end('Cache warmup busy'); return
        }
        if (!task) {
          task = fill(request,key).finally(() => { if (pending.get(key) === task) pending.delete(key) })
          pending.set(key,task)
        }
        entry = await task
      }
      if (response.destroyed) return
      if (!entry) { proxy(request,response); return }
      const gzip = acceptsGzip(request.headers['accept-encoding'])
      const body = gzip ? entry.encoded : entry.body
      const headers = { ...entry.headers, 'content-length':body.length, 'cache-control':`public, max-age=0, s-maxage=${entry.sharedTTL}`, 'x-portfolio-cache':state }
      headers.vary = [...new Set([...String(headers.vary || '').split(',').map(s => s.trim()).filter(Boolean),'Accept-Encoding'])].join(', ')
      if (gzip) headers['content-encoding'] = 'gzip'
      else delete headers['content-encoding']
      if (headers.etag && !headers.etag.startsWith('W/')) headers.etag = `W/${headers.etag}`
      response.writeHead(200,headers); response.end(body)
    } catch {
      if (!response.headersSent) response.writeHead(503, {'content-type':'text/plain','cache-control':'no-store'})
      response.end('Page temporarily unavailable')
    }
  })
  server.on('close', () => { invalidate(); agent.destroy() })
  // Lets a cluster primary clear this worker's cache after another worker saw a CMS write.
  server.invalidate = invalidate
  return server
}
