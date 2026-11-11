/* global __ENV */
import http from 'k6/http'
import { check, fail, sleep } from 'k6'
import { Rate, Counter } from 'k6/metrics'

const base = (__ENV.BASE_URL || 'http://127.0.0.1:3000').replace(/\/$/, '')
const mode = __ENV.MODE || 'rate'
const duration = __ENV.DURATION || '30s'
const abort = __ENV.ABORT_ON_FAIL !== 'false'
const positive = (key, fallback) => {
  const value = Number(__ENV[key] || fallback)
  if (!Number.isInteger(value) || value < 1) throw new Error(`${key} must be a positive integer`)
  return value
}
const rate = positive('RATE', 500)
const vus = positive('VUS', 100)
const maxVUs = positive('MAX_VUS', Math.max(vus, 300))
const think = Number(__ENV.THINK_SECONDS || '1')
if (!['rate','users'].includes(mode)) throw new Error('MODE must be rate or users')
if (maxVUs < vus || !Number.isFinite(think) || think < 0) throw new Error('Invalid MAX_VUS or THINK_SECONDS')
const paths = (__ENV.PATHS || '/').split(',')
if (paths.some(path => !path.startsWith('/') || path.startsWith('//'))) throw new Error('PATHS must contain relative paths')
const cached = new Rate('next_cache_hit')
const statuses = new Counter('http_responses_by_status')
const connections = new Counter('connection_failures')
const gatewayHit = new Rate('page_cache_hit')
const ramp = __ENV.RAMP === 'true'
const userStages = (__ENV.USER_STAGES || String(vus)).split(',').map(Number)
if (userStages.some(value=>!Number.isInteger(value)||value<1)) throw new Error('USER_STAGES must be positive integers')
const userProfile = userStages.flatMap(target=>[{duration:__ENV.RAMP_DURATION||'30s',target},{duration:__ENV.HOLD_DURATION||'30s',target}])
userProfile.push({duration:'10s',target:0})
const rateProfile = [{duration:__ENV.RAMP_DURATION||'15s',target:rate},{duration,target:rate},{duration:'5s',target:0}]
const requestHeaders = {'Accept-Encoding': __ENV.ACCEPT_ENCODING || 'gzip'}
export const options = {
  discardResponseBodies: true,
  scenarios: { portfolio: mode === 'rate' ? {
    ...(ramp ? {executor:'ramping-arrival-rate',startRate:Math.min(rate,50),stages:rateProfile} : {executor:'constant-arrival-rate',rate,duration}),
    timeUnit: '1s',
    preAllocatedVUs: vus, maxVUs: maxVUs,
  } : { executor: 'ramping-vus', startVUs:Math.min(10,userStages[0]), stages:userProfile } },
  thresholds: {
    http_req_failed: [{threshold:'rate<0.01',abortOnFail:abort,delayAbortEval:'5s'}], http_req_duration: [{threshold:'p(95)<1000',abortOnFail:abort,delayAbortEval:'10s'}], checks: ['rate>0.99'],
    ...(mode === 'rate' ? { dropped_iterations: ['count==0'] } : {}),
  },
  summaryTrendStats: ['avg','med','p(90)','p(95)','p(99)','max'],
}
export function setup() {
  for (const path of paths) {
    const result = http.get(`${base}${path}`, {timeout:'10s', headers:requestHeaders, tags:{phase:'warmup'}})
    if (result.status !== 200) fail(`Warmup failed for ${path}: HTTP ${result.status}`)
    console.log(`Warmup ${path}: status=${result.status} next-cache=${result.headers['X-Nextjs-Cache'] || 'not supplied'}`)
  }
}
export default function () {
  const path = paths[Math.floor(Math.random()*paths.length)]
  const result = http.get(`${base}${path}`, {timeout:'10s',headers:requestHeaders,tags:{name:path}})
  check(result, {'HTTP status is 200': response => response.status === 200})
  statuses.add(1,{status:String(result.status)})
  connections.add(result.status === 0 ? 1 : 0)
  cached.add(result.headers['X-Nextjs-Cache'] === 'HIT')
  gatewayHit.add(result.headers['X-Portfolio-Cache'] === 'HIT')
  if (mode === 'users') sleep(think)
}
