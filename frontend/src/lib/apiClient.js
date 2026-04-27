import axios from 'axios'

const apiBaseUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000'

const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 30000,
})

let tokenGetter = () => null

export function registerTokenProvider(getTokenFn) {
  tokenGetter = getTokenFn
}

apiClient.interceptors.request.use((config) => {
  const token = tokenGetter?.()
  if (token) {
    config.headers = config.headers ?? {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

export default apiClient
