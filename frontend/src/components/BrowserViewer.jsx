import { useEffect, useMemo, useState } from 'react'
import apiClient from '../lib/apiClient'

const DEFAULT_TTL_SECONDS = Number(import.meta.env.VITE_SESSION_TTL_SECONDS || 300)
const NOVNC_CLIENT_URL = import.meta.env.VITE_NOVNC_CLIENT_URL || 'http://localhost:6080/vnc.html'

function BrowserViewer({ ttlSeconds = DEFAULT_TTL_SECONDS }) {
  const [session, setSession] = useState(null)
  const [secondsLeft, setSecondsLeft] = useState(ttlSeconds)
  const [status, setStatus] = useState('idle')
  const [error, setError] = useState('')

  useEffect(() => {
    if (!session) return undefined
    const timerId = setInterval(() => {
      setSecondsLeft((current) => {
        if (current <= 1) return 0
        return current - 1
      })
    }, 1000)
    return () => clearInterval(timerId)
  }, [session, ttlSeconds])

  useEffect(() => {
    if (secondsLeft === 0 && session) {
      void endSession()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [secondsLeft])

  const wsPath = useMemo(() => {
    if (!session?.session_id) return ''
    const base = (import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000').replace('http', 'ws')
    return `${base}/ws/stream/${session.session_id}`
  }, [session])

  const noVncUrl = useMemo(() => {
    if (!wsPath) return ''
    const encodedPath = encodeURIComponent(wsPath.replace(/^ws(s)?:\/\//, ''))
    return `${NOVNC_CLIENT_URL}?autoconnect=true&path=${encodedPath}&reconnect=true`
  }, [wsPath])

  const startSession = async () => {
    try {
      setError('')
      setStatus('creating')
      const response = await apiClient.post('/session/create')
      setSession(response.data)
      setSecondsLeft(ttlSeconds)
      setStatus('running')
    } catch (sessionError) {
      setStatus('error')
      setError(sessionError?.response?.data?.detail || 'Failed to start session')
    }
  }

  async function endSession() {
    if (!session?.session_id) return
    try {
      setStatus('ending')
      await apiClient.delete(`/session/${session.session_id}`)
      setSession(null)
      setSecondsLeft(ttlSeconds)
      setStatus('idle')
    } catch (sessionError) {
      setStatus('error')
      setError(sessionError?.response?.data?.detail || 'Failed to end session')
    }
  }

  const formatTime = (total) => {
    const mins = String(Math.floor(total / 60)).padStart(2, '0')
    const secs = String(total % 60).padStart(2, '0')
    return `${mins}:${secs}`
  }

  return (
    <section className="rounded-xl border border-slate-700 bg-slate-800 p-5">
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={startSession}
          disabled={Boolean(session) || status === 'creating'}
          className="rounded-lg bg-indigo-500 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-400 disabled:opacity-50"
        >
          Start Session
        </button>
        <button
          type="button"
          onClick={() => void endSession()}
          disabled={!session}
          className="rounded-lg border border-slate-600 px-4 py-2 text-sm text-slate-200 hover:bg-slate-700 disabled:opacity-50"
        >
          End Session
        </button>
        <span className="text-sm text-slate-300">Timer: {formatTime(secondsLeft)}</span>
        <span className="text-xs uppercase tracking-wide text-indigo-300">Status: {status}</span>
      </div>

      {error ? <p className="mt-3 text-sm text-rose-400">{error}</p> : null}

      {session ? (
        <div className="mt-4 space-y-3">
          <p className="text-xs text-slate-400 break-all">Session ID: {session.session_id}</p>
          <p className="text-xs text-slate-500 break-all">Proxy WS: {wsPath}</p>
          <iframe
            title="Isolated browser noVNC session"
            src={noVncUrl}
            className="h-[620px] w-full rounded-lg border border-slate-600 bg-black"
          />
        </div>
      ) : (
        <p className="mt-4 text-sm text-slate-300">
          Start a secure browser session to open the noVNC viewer.
        </p>
      )}
    </section>
  )
}

export default BrowserViewer
