import { useState } from 'react'

function BrowsePage() {
  const [sessionId, setSessionId] = useState('')
  const [connectionState, setConnectionState] = useState('idle')
  const [lastMessage, setLastMessage] = useState('No stream data yet')

  const backendWsUrl = (import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000').replace(
    'http',
    'ws',
  )

  const connect = () => {
    setConnectionState('connecting')
    const ws = new WebSocket(`${backendWsUrl}/ws/stream/${sessionId}`)
    ws.binaryType = 'arraybuffer'

    ws.onopen = () => setConnectionState('connected')
    ws.onclose = () => setConnectionState('closed')
    ws.onerror = () => setConnectionState('error')
    ws.onmessage = (event) => {
      if (typeof event.data === 'string') {
        setLastMessage(event.data)
      } else {
        setLastMessage(`Received binary frame (${event.data.byteLength} bytes)`)
      }
    }
  }

  return (
    <section>
      <h2 className="text-2xl font-semibold text-white">Isolated Browser</h2>
      <p className="mt-2 text-slate-300">
        Connect a session to stream noVNC traffic through backend WebSocket proxy.
      </p>

      <div className="mt-6 rounded-xl border border-slate-700 bg-slate-800 p-5">
        <label className="block text-sm text-slate-200" htmlFor="session-id">
          Session ID
        </label>
        <input
          id="session-id"
          type="text"
          value={sessionId}
          onChange={(event) => setSessionId(event.target.value)}
          placeholder="Enter session id from docker_manager"
          className="mt-2 w-full rounded-lg border border-slate-600 bg-slate-900 px-3 py-2 text-white outline-none ring-indigo-500 focus:ring-2"
        />

        <button
          type="button"
          disabled={!sessionId}
          onClick={connect}
          className="mt-4 rounded-lg bg-indigo-500 px-4 py-2 font-medium text-white hover:bg-indigo-400 disabled:opacity-60"
        >
          Connect stream
        </button>

        <div className="mt-5 rounded-lg border border-slate-600 bg-slate-900 p-4">
          <p className="text-sm text-slate-300">
            Connection state: <span className="font-semibold text-indigo-300">{connectionState}</span>
          </p>
          <p className="mt-2 text-xs text-slate-400 break-all">
            WS URL: {`${backendWsUrl}/ws/stream/${sessionId || '{session_id}'}`}
          </p>
          <p className="mt-3 text-sm text-slate-200">{lastMessage}</p>
        </div>
      </div>
    </section>
  )
}

export default BrowsePage
