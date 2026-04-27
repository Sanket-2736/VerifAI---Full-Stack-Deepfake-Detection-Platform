import { useMemo, useState } from 'react'
import apiClient from '../lib/apiClient'

const MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024
const ACCEPTED_PREFIXES = ['image/', 'video/']

function DropzoneUpload({ onUploaded, endpoint = '/api/detect' }) {
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [isUploading, setIsUploading] = useState(false)

  const helperText = useMemo(() => {
    if (!file) return 'Drag and drop an image/video file (max 50MB).'
    return `${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`
  }, [file])

  const validateFile = (nextFile) => {
    if (!nextFile) return 'No file selected'
    const validType = ACCEPTED_PREFIXES.some((prefix) => nextFile.type.startsWith(prefix))
    if (!validType) return 'Only image and video files are allowed'
    if (nextFile.size > MAX_FILE_SIZE_BYTES) return 'File exceeds 50MB limit'
    return ''
  }

  const pickFile = (nextFile) => {
    const validationError = validateFile(nextFile)
    setError(validationError)
    if (!validationError) setFile(nextFile)
  }

  const onDrop = (event) => {
    event.preventDefault()
    setIsDragging(false)
    pickFile(event.dataTransfer.files?.[0] || null)
  }

  const submit = async () => {
    if (!file || isUploading) return
    setError('')
    setIsUploading(true)
    setUploadProgress(0)

    const formData = new FormData()
    formData.append('file', file)

    try {
      let response
      try {
        response = await apiClient.post(endpoint, formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
          onUploadProgress: (event) => {
            if (!event.total) return
            setUploadProgress(Math.round((event.loaded / event.total) * 100))
          },
        })
      } catch {
        // Fallback to batch endpoint for current backend scaffold.
        const batchData = new FormData()
        batchData.append('files', file)
        response = await apiClient.post('/api/detect/batch', batchData, {
          headers: { 'Content-Type': 'multipart/form-data' },
          onUploadProgress: (event) => {
            if (!event.total) return
            setUploadProgress(Math.round((event.loaded / event.total) * 100))
          },
        })
      }

      onUploaded?.({
        sourceFile: file,
        response: response.data,
      })
    } catch (uploadError) {
      setError(uploadError?.response?.data?.detail || 'Upload failed')
    } finally {
      setIsUploading(false)
    }
  }

  return (
    <section className="rounded-xl border border-slate-700 bg-slate-800 p-5">
      <div
        onDrop={onDrop}
        onDragOver={(event) => {
          event.preventDefault()
          setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        className={`rounded-xl border-2 border-dashed p-8 text-center transition ${
          isDragging ? 'border-indigo-400 bg-indigo-500/10' : 'border-slate-600 bg-slate-900/50'
        }`}
      >
        <p className="text-sm text-slate-200">{helperText}</p>
        <input
          type="file"
          accept="image/*,video/*"
          className="mt-4 block w-full cursor-pointer text-sm text-slate-300 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-500 file:px-3 file:py-2 file:text-white"
          onChange={(event) => pickFile(event.target.files?.[0] || null)}
        />
      </div>

      {error ? <p className="mt-3 text-sm text-rose-400">{error}</p> : null}

      {isUploading ? (
        <div className="mt-4">
          <div className="h-2 rounded-full bg-slate-700">
            <div
              className="h-2 rounded-full bg-indigo-400 transition-all"
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
          <p className="mt-2 text-xs text-slate-300">{uploadProgress}% uploaded</p>
        </div>
      ) : null}

      <button
        type="button"
        onClick={submit}
        disabled={!file || isUploading}
        className="mt-4 rounded-lg bg-indigo-500 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-400 disabled:opacity-50"
      >
        {isUploading ? 'Uploading...' : 'Submit for Detection'}
      </button>
    </section>
  )
}

export default DropzoneUpload
