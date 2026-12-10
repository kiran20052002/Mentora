import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { apiRequest, setUnauthorizedHandler } from '../lib/api'

const TOKEN_STORAGE_KEY = 'mentora_access_token'
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() =>
    localStorage.getItem(TOKEN_STORAGE_KEY)
  )
  const [user, setUser] = useState(null)
  const [organization, setOrganization] = useState(null)
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)))

  const clearSession = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
    setToken(null)
    setUser(null)
    setOrganization(null)
  }, [])

  // An expired or revoked token on any request ends the session, so protected
  // routes redirect to login instead of every page showing request errors.
  useEffect(() => {
    setUnauthorizedHandler(clearSession)
    return () => setUnauthorizedHandler(null)
  }, [clearSession])

  const saveSession = useCallback((authData) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, authData.access_token)
    setToken(authData.access_token)
    setUser(authData.user)
    setOrganization(authData.organization)
  }, [])

  useEffect(() => {
    let active = true
    if (!token) {
      setLoading(false)
      return undefined
    }

    apiRequest('/auth/me', { token })
      .then((data) => {
        if (!active) return
        setUser(data.user)
        setOrganization(data.organization)
      })
      .catch(() => {
        if (!active) return
        clearSession()
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [token, clearSession])

  const register = useCallback(
    async ({ name, email, password, organizationName }) => {
      const payload = {
        name,
        email,
        password,
        ...(organizationName?.trim()
          ? { organization_name: organizationName.trim() }
          : {}),
      }
      const data = await apiRequest('/auth/register', {
        method: 'POST',
        body: payload,
      })
      saveSession(data)
      return data
    },
    [saveSession]
  )

  const login = useCallback(
    async ({ email, password }) => {
      const data = await apiRequest('/auth/login', {
        method: 'POST',
        body: { email, password },
      })
      saveSession(data)
      return data
    },
    [saveSession]
  )

  const logout = useCallback(async () => {
    if (token) {
      try {
        await apiRequest('/auth/logout', { method: 'POST', token })
      } catch {
        // Clear client session even if token already expired
      }
    }
    clearSession()
  }, [token, clearSession])

  const updateOrganizationSettings = useCallback(
    async (updates) => {
      const updatedOrg = await apiRequest('/organizations/current/settings', {
        method: 'PATCH',
        token,
        body: updates,
      })
      setOrganization(updatedOrg)
      return updatedOrg
    },
    [token]
  )

  const value = {
    token,
    user,
    organization,
    loading,
    isAuthenticated: Boolean(token && user),
    register,
    login,
    logout,
    updateOrganizationSettings,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
