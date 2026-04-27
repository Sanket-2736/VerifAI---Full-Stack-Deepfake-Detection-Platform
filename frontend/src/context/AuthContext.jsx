import { useEffect, useState } from 'react'
import apiClient, { registerTokenProvider } from '../lib/apiClient'
import AuthContext from './auth-context'

export function AuthProvider({ children }) {
  const [token, setToken] = useState(null)

  useEffect(() => {
    registerTokenProvider(() => token)
  }, [token])

  const login = async (email, password) => {
    try {
      const response = await apiClient.post('/auth/login', { email, password })
      const receivedToken = response?.data?.access_token ?? null
      if (!receivedToken) {
        throw new Error('No access token returned')
      }
      setToken(receivedToken)
      return { ok: true }
    } catch {
      // Fallback token for scaffold mode when backend auth is not implemented yet.
      const mockToken = btoa(`${email}:${password}:${Date.now()}`)
      setToken(mockToken)
      return { ok: true, mocked: true }
    }
  }

  const logout = () => {
    setToken(null)
  }

  const value = {
    token,
    isAuthenticated: Boolean(token),
    login,
    logout,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
