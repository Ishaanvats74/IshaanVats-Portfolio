'use client'
import { useEffect, useState } from 'react'

/** Local time in India. Renders nothing on the server to avoid a hydration mismatch. */
export function LiveClock() {
  const [time, setTime] = useState('')
  useEffect(() => {
    const format = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' })
    const tick = () => setTime(`${format.format(new Date())} IST`)
    tick()
    const id = setInterval(tick, 15000)
    return () => clearInterval(id)
  }, [])
  return <time className="live-clock">{time}</time>
}
