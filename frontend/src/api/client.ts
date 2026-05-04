import axios, { type AxiosError } from 'axios'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

let isRefreshing = false
let refreshQueue: Array<(token: string) => void> = []

export const apiClient = axios.create({
  baseURL: '/api/v1',
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
})

apiClient.interceptors.request.use(config => {
  const auth = useAuthStore()
  if (auth.accessToken) {
    config.headers.Authorization = `Bearer ${auth.accessToken}`
  }
  return config
})

apiClient.interceptors.response.use(
  res => res,
  async (error: AxiosError) => {
    const auth = useAuthStore()
    const ui = useUiStore()
    const original = error.config as typeof error.config & { _retry?: boolean }

    if (error.response?.status === 401 && !original._retry) {
      const refreshToken = auth.getRefreshToken()
      if (!refreshToken) {
        auth.logout()
        window.location.href = '/login'
        return Promise.reject(error)
      }

      if (isRefreshing) {
        return new Promise(resolve => {
          refreshQueue.push((token: string) => {
            original!.headers!.Authorization = `Bearer ${token}`
            resolve(apiClient(original!))
          })
        })
      }

      original._retry = true
      isRefreshing = true

      try {
        const res = await axios.post('/api/v1/auth/refresh', { refresh_token: refreshToken })
        const { access_token, refresh_token } = res.data
        auth.setTokens(access_token, refresh_token)
        refreshQueue.forEach(cb => cb(access_token))
        refreshQueue = []
        original!.headers!.Authorization = `Bearer ${access_token}`
        return apiClient(original!)
      } catch {
        auth.logout()
        refreshQueue = []
        window.location.href = '/login'
        return Promise.reject(error)
      } finally {
        isRefreshing = false
      }
    }

    if (error.response?.status === 429) {
      const retryAfter = error.response.headers['retry-after']
      ui.addToast({
        type: 'warning',
        message: retryAfter
          ? `Slow down — try again in ${retryAfter}s`
          : 'Too many requests. Please wait a moment.',
      })
    } else if (error.response?.status && error.response.status >= 500) {
      ui.addToast({ type: 'error', message: 'Something went wrong on our end. Please try again.' })
    }

    // Normalize RFC 7807 errors
    const data = error.response?.data as Record<string, unknown> | undefined
    const normalized = new Error(
      (data?.detail as string) ?? (data?.title as string) ?? error.message
    )
    return Promise.reject(normalized)
  },
)
