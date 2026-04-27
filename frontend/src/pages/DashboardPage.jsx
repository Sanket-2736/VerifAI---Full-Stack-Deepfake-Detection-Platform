import { useEffect, useState } from 'react'
import apiClient from '../lib/apiClient'

function StatCard({ label, value }) {
  return (
    <div className="rounded-xl border border-slate-700 bg-slate-800 p-5">
      <p className="text-sm text-slate-400">{label}</p>
      <p className="mt-2 text-2xl font-semibold text-white">{value}</p>
    </div>
  )
}

function DashboardPage() {
  const [stats, setStats] = useState({
    detectionsRun: '-',
    sessionsActive: '-',
  })

  useEffect(() => {
    let isMounted = true
    const loadStats = async () => {
      try {
        const response = await apiClient.get('/api/health')
        if (!isMounted) return
        const sessions = response?.data?.docker_manager?.active_sessions ?? 0
        setStats({
          detectionsRun: 'N/A',
          sessionsActive: sessions,
        })
      } catch {
        if (isMounted) {
          setStats({
            detectionsRun: 'Unavailable',
            sessionsActive: 'Unavailable',
          })
        }
      }
    }
    loadStats()
    return () => {
      isMounted = false
    }
  }, [])

  return (
    <section>
      <h2 className="text-2xl font-semibold text-white">Dashboard</h2>
      <p className="mt-2 text-slate-300">System usage at a glance.</p>
      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <StatCard label="Detections run" value={stats.detectionsRun} />
        <StatCard label="Sessions active" value={stats.sessionsActive} />
      </div>
    </section>
  )
}

export default DashboardPage
