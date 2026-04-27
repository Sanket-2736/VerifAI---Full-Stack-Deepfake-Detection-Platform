import { useState } from 'react'
import apiClient from '../lib/apiClient'

function DetectPage() {
  const [files, setFiles] = useState([])
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const onSubmit = async (event) => {
    event.preventDefault()
    if (!files.length) return

    setLoading(true)
    setError('')
    setResult(null)

    const formData = new FormData()
    files.slice(0, 5).forEach((file) => formData.append('files', file))

    try {
      const response = await apiClient.post('/api/detect/batch', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setResult(response.data)
    } catch (requestError) {
      setError(requestError?.response?.data?.detail || 'Failed to analyze media')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section>
      <h2 className="text-2xl font-semibold text-white">Detect</h2>
      <p className="mt-2 text-slate-300">Upload up to 5 media files for deepfake analysis.</p>

      <form
        onSubmit={onSubmit}
        className="mt-6 rounded-xl border border-slate-700 bg-slate-800 p-5"
      >
        <input
          type="file"
          multiple
          accept="image/*,video/*"
          onChange={(event) => setFiles(Array.from(event.target.files || []))}
          className="block w-full cursor-pointer rounded-lg border border-slate-600 bg-slate-900 p-3 text-sm text-slate-200"
        />
        <button
          type="submit"
          disabled={loading || !files.length}
          className="mt-4 rounded-lg bg-indigo-500 px-4 py-2 font-medium text-white hover:bg-indigo-400 disabled:opacity-60"
        >
          {loading ? 'Analyzing...' : 'Run detection'}
        </button>
      </form>

      {error ? <p className="mt-4 text-sm text-rose-400">{error}</p> : null}

      {result ? (
        <pre className="mt-6 overflow-auto rounded-xl border border-slate-700 bg-slate-950 p-4 text-xs text-slate-200">
          {JSON.stringify(result, null, 2)}
        </pre>
      ) : null}
    </section>
  )
}

export default DetectPage
