import { apiJson, apiRequest } from './client'

export interface SessionUser {
  id: number
  username: string
  email: string
  created_at: string
}

export async function login(
  usernameOrEmail: string,
  password: string,
): Promise<SessionUser> {
  return apiJson<SessionUser>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username_or_email: usernameOrEmail, password }),
  })
}

export async function register(
  username: string,
  email: string,
  password: string,
): Promise<SessionUser> {
  return apiJson<SessionUser>('/auth/register', {
    method: 'POST',
    body: JSON.stringify({ username, email, password }),
  })
}

export async function logout(): Promise<void> {
  await apiRequest('/auth/logout', { method: 'POST' })
}

export async function getCurrentUser(): Promise<SessionUser> {
  return apiJson<SessionUser>('/auth/me')
}
