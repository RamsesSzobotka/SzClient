import { useCallback, useEffect, useMemo, useState } from 'react'

import {
  getCurrentUser,
  login as loginRequest,
  logout as logoutRequest,
  register as registerRequest,
  type SessionUser,
} from '../api/auth'
import { UNAUTHORIZED_EVENT } from '../api/client'
import { SessionContext } from './session'

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true

    getCurrentUser()
      .then((currentUser) => {
        if (active) setUser(currentUser)
      })
      .catch(() => {
        if (active) setUser(null)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    // A 401 on any non-auth call means the cookie expired or was revoked.
    function handleUnauthorized() {
      setUser(null)
    }

    window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized)
    return () => {
      active = false
      window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized)
    }
  }, [])

  const login = useCallback(async (usernameOrEmail: string, password: string) => {
    setUser(await loginRequest(usernameOrEmail, password))
  }, [])

  const register = useCallback(async (username: string, email: string, password: string) => {
    setUser(await registerRequest(username, email, password))
  }, [])

  const logout = useCallback(async () => {
    try {
      await logoutRequest()
    } finally {
      setUser(null)
    }
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, register, logout }),
    [user, loading, login, register, logout],
  )

  return <SessionContext value={value}>{children}</SessionContext>
}
