# Production performance audit - 27 October 2026

## Outcome

The measured local bottleneck is public-response serving in one `next start` process, even when documents are already cached. An **opt-in** public-document gateway substantially improves the comparable 500-requests/second test. `npm start`, Vercel deployment, the UI, authentication, SQL pool and data remain unchanged. No Redis, worker cluster, paid service or dependency was added.

The original 8,000-user result is unverified. No original report containing the supplied 4.11-second p95, 45.89% failures and 1,420 checks/second was available. `audit-report.json` is an npm vulnerability report, not k6 output. New raw results, including failures, are retained here. This audit does **not** certify 8,000 concurrent users or dependable 2,000 requests/second.

## Architecture and request flows

- Next.js 16.4.3 App Router, React 19.3.1, npm/package-lock, Payload 3.92 in the same application. Public routes use Server Components plus interactive client navigation, GSAP, filters and cards.
- The build manifest confirms homepage/public archives are statically generated with 3,600-second ISR. Detail pages use generated params/on-demand rendering. Admin, REST and Server Functions remain dynamic. No preexisting request middleware, Redis, Nginx deployment or application Dockerfile was found. Both next.config.mjs and next.config.ts exist; runtime logs identify next.config.mjs as the active config. The legacy Compose file defines only PostgreSQL and no CPU/memory quotas; tests ran Node directly, not Docker.
- `src/lib/data.ts` uses `unstable_cache`, one-hour TTL and the `portfolio` tag. Public reads retain `overrideAccess:false`, explicit published filtering, depth 2 and a 500-record cap. Detail lookups scan the cached collection array. Slugs already have unique indexes.
- Neon uses pooled runtime/direct migration URLs, verified TLS and a five-connection pool with a 20-second acquisition timeout. No pool/index/schema changes were justified by this cache-hit test. Cold/depth-2 queries may need separate profiling, but N+1 or pool exhaustion was not established.
- Payload handles Users/session/JWT authentication, explicit CSRF origins, authenticated writes, published reads and S3-compatible uploads. Media read access is intentionally public in the existing configuration. Relevant writes invalidate Next's `portfolio` cache.
- Main routes: public home, archives and details; `src/app/(payload)/api/[...slug]/route.ts` forwards REST verbs to Payload; admin catch-all/layout provide Payload views and Server Functions. There is no separate business backend to duplicate.
- Public flow: browser -> Vercel CDN or local Next -> static/cache response; regeneration/misses -> Payload Local API -> Neon/S3. Admin/API requests use the configured auth/access rules.
- A single read-only live request returned HTTP 200, `server: Vercel`, `x-vercel-cache: HIT`, Brotli, and age 3265. Managed CDN/serverless scaling differs from one Windows Next process. No live-site load test or deployment was performed.

## Ranked findings

| Finding | Confidence | Evidence and limitation |
| --- | --- | --- |
| Local public HTTP path saturates the Node event loop despite cache hits | High for this workload | Direct gzip run scheduled 500/s but delivered about 116/s, p95 2,074 ms, p99 2,605 ms and 5,681 dropped iterations. All completed documents were Next cache hits. Logs showed 100% event-loop busy, roughly 104-107% CPU relative to one core and p99 loop-delay samples around 1.1-1.2 seconds. This is not an absolute capacity ceiling. |
| Original script conflates users and request rate | High for code behavior | It ramps to 4,000 VUs and sleeps 0.1s, permitting roughly 40,000 requests/s when responses are fast. It retains bodies. Thousands of JS runtimes and approximately 115KB uncompressed documents can burden a shared generator. Original generator telemetry was not supplied. |
| Bursts/high-rate delivery remain variable | Observed; precise cause unresolved | First flat 2,000/s attempt had 10.56% connection failures and 19,416 dropped iterations. Both servers stayed alive. One gradual repeat passed; final gradual repeat had zero HTTP failures but dropped 4,111 iterations. No socket/backlog/generator trace proves the exact cause. |
| Spare aggregate CPU is not spare event-loop capacity | High | Host reports 12 logical CPUs. One event loop can saturate with many cores idle. Free RAM fell below 1GiB during inspection, so an 8,000-VU same-machine extrapolation is unsound. |
| Database exhaustion is not proven here | High as a limitation | Steady-state documents were cache hits. No original DB wait/query/pool trace exists. Raising pool sizes or adding Redis/indexes would not target this demonstrated path. |

`experimental.cpus:2` controls build/static-generation work, not twelve-way HTTP execution. Multiple Next instances also require coordinated cache invalidation/deployment keys. Those changes were not made.

## Changes and consistency

`scripts/public-gateway.mjs` caches only explicitly allowlisted anonymous, query-free GET documents: home, Projects, Certificates, Activities, Hackathons, Events, Experience, Resume, Writing and About. It fronts the unchanged built-in Next server, not a replacement application router.

- Default two-second TTL, maximum five seconds, additionally bounded by origin freshness. Stored bodies are capped at 16MiB/32 entries, a fill at 1MiB, and unique pending fills are bounded. These are body-cache bounds, not whole-process RSS limits.
- Identical misses share one read. Identity/gzip buffers are built once per fill and reused. Next compression remains enabled for bypass traffic.
- Cookies, Authorization, RSC/prefetch, query strings, conditional/range requests, admin/API paths and mutations bypass the cache. Private/no-store/no-cache, Set-Cookie, zero shared TTL, unknown Vary, errors and non-HTML responses are not stored.
- Successful CMS/admin writes clear pages; generation checks stop earlier in-flight reads from restoring old content. Edits outside this gateway can add up to the short gateway TTL beyond Next's own revalidation timing. `PAGE_CACHE_TTL_MS=0` disables this layer.
- Pass-through preserves multipart bytes, authorization, cookies, response cookies/statuses and streaming. Its five-minute request bound preserves the usual Node request window; fills are shorter. The internal HTTP agent is bounded instead of fanning every document miss into Next.
- `scripts/start-production.mjs` owns one loopback Next process, warms the homepage before readiness, drains on shutdown with a deadline and reports unexpected exits. Windows preload paths use file URLs. Next retains its normal environment-file precedence. `X-Portfolio-Cache` exposes HIT/MISS/COALESCED/BYPASS.
- `start:cached` is opt-in. Default start/dev/build and Vercel behavior remain intact. Production CSRF origins are not expanded.

`load-test.js` now separates arrival-rate tests from VU profiles, discards bodies, keeps connection reuse, supports gradual stages/explicit think time, records status/cache/connection failures, and automatically aborts unhealthy runs. Targets remain <1% HTTP failures, p95 <1s, >99% checks and zero dropped iterations in rate mode. `ABORT_ON_FAIL=false` permits an explicitly bounded diagnostic comparison; it does not change thresholds.

`scripts/runtime-metrics.mjs` optionally emits timestamp/PID, CPU relative to one core, event-loop busy/p99 delay, RSS and heap every five seconds. It logs no content, tokens or connection strings. This is stdout instrumentation, not an installed Grafana/Prometheus service.

Existing rendering/ISR and data caching were appropriate and retained. No SSR-to-client-fetching rewrite, database concurrency increase or background-job system was introduced. Homepage emitted script references totalled 789,484 uncompressed bytes including a nomodule polyfill; this is not transferred browser bytes or Web Vitals. A trial rich-text Server Component split saved only 225 bytes and was reverted. See `frontend-assets.json`. UI/animation behavior is unchanged in this pass.

## Measurements and limitations

See [results.md](results.md) and the linked JSON files. Comparable before/final runs use anonymous GET `/`, gzip, scheduled 500/s, 15 seconds, 100 preallocated VUs and a 200-VU ceiling on the same host. They include one warmup request. Before delivered ~116/s with p95 2,073.83ms; final delivered ~495/s with p95 14.69ms. HTTP errors were zero in both; dropped iterations improved from 5,681 to zero. Allocated VUs and host conditions constrain delivered throughput, so do not label it an absolute server ceiling.

Earlier cached 500/s p95 was 5.42ms; the later, more conservative final value is reported above. A 15-second ramp + 20-second 2,000/s hold + five-second ramp-down first passed (60,375 requests, full-run mean ~1,509/s, p95 2.15ms). Final repeat delivered 56,264 including warmup, zero HTTP errors, p95 198.78ms, p99 308.84ms, but dropped 4,111 iterations: **delivery target failed**. The full-run mean is not the hold's request rate, and neither rate is a concurrent-user count.

During final 500/s samples, gateway used roughly 44-48% of one core and Next 0.9-2.8%, versus the earlier direct logs above. Gateway RSS was ~62-65MiB plus Next ~90-92MiB. `final-runtime.jsonl` maps gateway PID 12108 and Next PID 1360. These are short shared-host samples, not controlled memory-leak statistics; fresh/regenerated origin states also differ. No hours-long soak was performed.

The conservative final check held 1,000/s for 60 seconds after a 15-second ramp and before a five-second ramp-down. It completed 70,375 requests including warmup, with zero HTTP failures, zero dropped iterations, p95 11.83ms and p99 25.94ms. Full-run mean was approximately 879/s because the ramps are included. A three-VU four-page HTTP browsing smoke also passed (174 requests including four warmups, p95 33.75ms). This is not an 8,000-user or long-soak certificate.

## Commands and optional environment

Measured Node 24.22.1 and k6 2.2.0. No npm dependency or .env credential was added/changed. Existing production guards require `ALLOW_FIRST_USER=false` and the configured production origin/storage/secrets. For local production checks, setting the flag below affects only that shell.

```powershell
npm run build
# Stop a dev server using the same port first.
$env:ALLOW_FIRST_USER='false'
npm run start:cached -- --hostname 127.0.0.1 --port 3000
```

`npm start` still runs direct Next. Use `npm run dev` for local CMS editing; production admin retains its configured trusted HTTPS origin. Optional cached-mode settings: `PAGE_CACHE_TTL_MS` (default 2000, 0-5000), `NEXT_UPSTREAM_PORT` (public port+1), `PERF_METRICS=true`. Set metrics in the shell before `start:profile`. No required environment changes beyond existing production settings.

For a same-origin before/after comparison, first terminal:

```powershell
$env:ALLOW_FIRST_USER='false'
$env:PERF_METRICS='true'
npm run start:profile -- --hostname 127.0.0.1 --port 3100
```

Second terminal:

```powershell
$env:ALLOW_FIRST_USER='false'
$env:PAGE_CACHE_UPSTREAM='http://127.0.0.1:3100'
npm run start:cached -- --hostname 127.0.0.1 --port 3101
```

Third terminal, sequentially and without compiler/build jobs:

```powershell
k6 run -e BASE_URL=http://127.0.0.1:3100 -e RATE=500 -e DURATION=15s -e VUS=100 -e MAX_VUS=200 -e ABORT_ON_FAIL=false --summary-export docs/performance/direct-repeat.json load-test.js
k6 run -e BASE_URL=http://127.0.0.1:3101 -e RATE=500 -e DURATION=15s -e VUS=100 -e MAX_VUS=200 -e ABORT_ON_FAIL=false --summary-export docs/performance/cached-repeat.json load-test.js
k6 run -e BASE_URL=http://127.0.0.1:3101 -e RATE=1000 -e RAMP=true -e RAMP_DURATION=15s -e DURATION=60s -e VUS=100 -e MAX_VUS=250 --summary-export docs/performance/steady-repeat.json load-test.js
```

For a mixed HTTP browsing profile:

```powershell
k6 run -e BASE_URL=http://127.0.0.1:3000 -e MODE=users -e USER_STAGES=100,500 -e RAMP_DURATION=30s -e HOLD_DURATION=30s -e THINK_SECONDS=1 -e PATHS=/,/projects,/about,/certificates load-test.js
```

Review each stable profile before increasing users through 100, 500, 1000, 2000, 4000, 6000, 8000. High VU runs belong on a separate authorized generator with its CPU/RAM/network monitored. This HTTP script does not execute JavaScript, fetch every asset or automatically reproduce Next Link RSC navigation. Authenticated load requires a disposable staging account and separately authorized profile; none was run against real admin accounts. No load command here targets production Vercel.

## Verification and next steps

Build, lint, typecheck, tests and public route smoke checks are tracked in VERIFICATION.md. Gateway tests cover cold coalescing, encoding, privacy/RSC isolation, private/Set-Cookie rejection, TTL/entry limits, invalidation/read-write races, origin freshness/Vary and multipart/header preservation. Production data was not written by these fixtures.

Still missing: original Grafana/k6 export and socket/process logs, generator CPU/RAM/network traces, database query/wait/pool metrics, real-browser RSC/assets/Web Vitals, realistic authenticated load, cold-recovery and long-soak results. This single-instance gateway does not coordinate invalidation across instances; out-of-band writes rely on the short TTL. Vercel should keep its native CDN/scaling model. A public self-hosted deployment still needs its normal TLS/reverse-proxy operations. No new production infrastructure was deployed.

## Files

`public-gateway.mjs` provides caching/pass-through; `start-production.mjs` owns readiness/lifecycle; `runtime-metrics.mjs` provides opt-in logs. `load-test.js` supplies reproducible rate/VU profiles; `tests/public-gateway.test.ts` covers isolation and consistency. Package scripts add `start:cached`, `start:profile`, their existing production guards and `load:test`. `.gitignore` keeps raw logs local while JSON failures remain checked in. README, `.env.example`, VERIFICATION and this folder document use/results. Next regenerates `next-env.d.ts` during builds.

References: installed Next 16.4.3 self-hosting/cache/compression docs; [Next self-hosting](https://nextjs.org/docs/app/guides/self-hosting), [Grafana large-test guidance](https://grafana.com/docs/k6/latest/testing-guides/running-large-tests/), [k6 metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/).
