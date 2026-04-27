import { useEffect, useMemo, useState } from 'react'

function ThreatFeed() {
  const [events, setEvents] = useState([])
  const [connectionState, setConnectionState] = useState('connecting')

  const wsUrl = useMemo(() => {
    const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000'
    return `${backendUrl.replace('http', 'ws')}/ws/feed`
  }, [])

  useEffect(() => {
    let socket
    let reconnectTimer

    const connect = () => {
      setConnectionState('connecting')
      socket = new WebSocket(wsUrl)

      socket.onopen = () => setConnectionState('connected')
      socket.onclose = () => {
        setConnectionState('disconnected')
        reconnectTimer = setTimeout(connect, 2500)
      }
      socket.onerror = () => setConnectionState('error')
      socket.onmessage = (messageEvent) => {
        try {
          const parsed = JSON.parse(messageEvent.data)
          setEvents((previous) => [parsed, ...previous].slice(0, 20))
        } catch {
          // Ignore malformed websocket payloads.
        }
      }
    }

    connect()

    return () => {
      clearTimeout(reconnectTimer)
      if (socket && socket.readyState <= 1) {
        socket.close()
      }
    }
  }, [wsUrl])

  const getSeverityStyles = (probability) => {
    if (probability > 0.85) {
      return 'border-rose-500/80 bg-rose-500/15 text-rose-200'
    }
    return 'border-amber-500/80 bg-amber-500/15 text-amber-200'
  }

  return (
    <section className="rounded-xl border border-slate-700 bg-slate-800 p-5">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-lg font-semibold text-white">Real-time Threat Feed</h3>
        <span className="text-xs uppercase tracking-wide text-slate-400">{connectionState}</span>
      </div>

      {events.length === 0 ? (
        <p className="text-sm text-slate-400">No fake detections yet.</p>
      ) : (
        <div className="space-y-3">
          {events.map((event, index) => {
            const probability = Number(event.fake_probability || 0)
            const styles = getSeverityStyles(probability)
            return (
              <article
                key={`${event.timestamp}-${index}`}
                className={`animate-pulse rounded-lg border px-4 py-3 shadow ${styles}`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="relative inline-flex h-3 w-3">
                      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-60" />
                      <span className="relative inline-flex h-3 w-3 rounded-full bg-current" />
                    </span>
                    <p className="text-sm font-medium uppercase">{event.media_type} threat</p>
                  </div>
                  <p className="text-sm font-semibold">
                    {(probability * 100).toFixed(1)}% fake confidence
                  </p>
                </div>
                <p className="mt-2 text-xs opacity-90">
                  Region: {typeof event.region === 'string' ? event.region : JSON.stringify(event.region)}
                </p>
                <p className="mt-1 text-xs opacity-80">
                  {new Date(event.timestamp).toLocaleString()}
                </p>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

export default ThreatFeed
