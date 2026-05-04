import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { authApi } from '@/api/auth'
import type { LoginRequest } from '@/types'
import { useRouter } from 'vue-router'

export function useAuth() {
  const auth = useAuthStore()
  const ui = useUiStore()
  const router = useRouter()

  async function login(credentials: LoginRequest): Promise<void> {
    const { data: tokens } = await authApi.login(credentials)
    auth.setTokens(tokens.access_token, tokens.refresh_token)
    const { data: user } = await authApi.me()
    auth.setUser(user)
  }

  async function logout(): Promise<void> {
    auth.logout()
    await router.push('/login')
  }

  async function tryRestoreSession(): Promise<boolean> {
    const refreshToken = auth.getRefreshToken()
    if (!refreshToken) return false
    try {
      const { data: tokens } = await authApi.refresh(refreshToken)
      auth.setTokens(tokens.access_token, tokens.refresh_token)
      const { data: user } = await authApi.me()
      auth.setUser(user)
      return true
    } catch {
      auth.logout()
      return false
    }
  }

  return { login, logout, tryRestoreSession, auth, ui }
}
