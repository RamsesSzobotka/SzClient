import { createContext } from 'react'

import type { SessionUser } from '../api/auth'

export interface SessionValue {
  user: SessionUser | null
  loading: boolean
  login: (usernameOrEmail: string, password: string) => Promise<void>
  register: (username: string, email: string, password: string) => Promise<void>
  logout: () => Promise<void>
}

export const SessionContext = createContext<SessionValue | null>(null)
