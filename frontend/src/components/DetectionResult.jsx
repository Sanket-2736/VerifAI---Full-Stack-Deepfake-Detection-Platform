import { useEffect, useMemo, useState } from 'react'

function AnimatedCircularProgress({ value }) {
  const [animatedValue, setAnimatedValue] = useState(0)
  const radius = 54
  const circumference = 2 * Math.PI * radius

  useEffect(() => {
    const target = Math.max(0, Math.min(100, value))
    let rafId
    let current = 0
    const tick = () => {
      current += (target - current) * 0.12
      if (Math.abs(target - current) < 0.2) {
        setAnimatedValue(target)
        return
      }
      setAnimatedValue(current)
      rafId = requestAnimationFrame(tick)
    }
    rafId = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(rafId)
  }, [value])

  return (
    <div className="relative h-36 w-36">
      <svg viewBox="0 0 140 140" className="h-full w-full -rotate-90">
        <circle cx="70" cy="70" r={radius} fill="none" stroke="#334155" strokeWidth="12" />
        <circle
          cx="70"
          cy="70"
          r={radius}
          fill="none"
          stroke="#818cf8"
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference - (animatedValue / 100) * circumference}
        />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center text-xl font-semibold text-white">
        {Math.round(animatedValue)}%
      </div>
    </div>
  )
}

function DetectionResult({ detection, previewUrl }) {
  const faces = useMemo(() => {
    if (Array.isArray(detection?.results)) return detection.results
    if (Array.isArray(detection)) return detection
    return []
  }, [detection])

  const primary = faces[0] || {}
  const verdict = String(primary?.verdict || 'unknown').toUpperCase()
  const confidence = Number(primary?.confidence || 0) * 100
  const isFake = verdict === 'FAKE'

  return (
    <section className="rounded-xl border border-slate-700 bg-slate-800 p-5">
      <div className="flex flex-wrap items-center gap-5">
        <span
          className={`rounded-full px-4 py-1 text-sm font-semibold ${
            isFake ? 'bg-rose-500/20 text-rose-300' : 'bg-emerald-500/20 text-emerald-300'
          }`}
        >
          {verdict}
        </span>
        <AnimatedCircularProgress value={confidence} />
      </div>

      {previewUrl ? (
        <div className="relative mt-5 overflow-hidden rounded-lg border border-slate-600">
          <img src={previewUrl} alt="Uploaded media preview" className="w-full object-contain" />
          {faces.map((face, index) => {
            const loc = face?.face_location || {}
            const imageWidth = face?.image_width || 1
            const imageHeight = face?.image_height || 1
            const left = ((loc.x1 || 0) / imageWidth) * 100
            const top = ((loc.y1 || 0) / imageHeight) * 100
            const width = (((loc.x2 || 0) - (loc.x1 || 0)) / imageWidth) * 100
            const height = (((loc.y2 || 0) - (loc.y1 || 0)) / imageHeight) * 100
            return (
              <div
                key={`face-${index}`}
                className="pointer-events-none absolute border-2 border-indigo-400"
                style={{ left: `${left}%`, top: `${top}%`, width: `${width}%`, height: `${height}%` }}
                title={`${face?.verdict || 'unknown'} (${Math.round((face?.confidence || 0) * 100)}%)`}
              />
            )
          })}
        </div>
      ) : null}
    </section>
  )
}

export default DetectionResult
