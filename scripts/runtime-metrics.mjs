import { monitorEventLoopDelay, performance } from 'node:perf_hooks'

// Opt-in only; reports process health, never URLs, headers, credentials or content.
if (process.env.PERF_METRICS === 'true') {
  const delay = monitorEventLoopDelay({ resolution: 20 })
  delay.enable()
  let cpu = process.cpuUsage()
  let elapsed = performance.now()
  let utilization = performance.eventLoopUtilization()
  setInterval(() => {
    const now = performance.now()
    const nextCPU = process.cpuUsage()
    const nextUtilization = performance.eventLoopUtilization()
    const interval = performance.eventLoopUtilization(nextUtilization, utilization)
    const memory = process.memoryUsage()
    console.log(JSON.stringify({
      source: 'portfolio-runtime', timestamp: new Date().toISOString(), pid: process.pid,
      cpuCorePercent: +(((nextCPU.user-cpu.user+nextCPU.system-cpu.system)/1000)/(now-elapsed)*100).toFixed(1),
      eventLoopBusyPercent: +(interval.utilization*100).toFixed(1),
      eventLoopP99ms: +(delay.percentile(99)/1e6).toFixed(1),
      rssMiB: Math.round(memory.rss/2**20), heapMiB: Math.round(memory.heapUsed/2**20),
    }))
    cpu = nextCPU; elapsed = now; utilization = nextUtilization; delay.reset()
  }, 5000).unref()
}
