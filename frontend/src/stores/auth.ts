import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { UserResponse, UserRole } from '@/types'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserResponse | null>(null)
  const accessToken = ref<string | null>(null)

  const isAuthenticated = computed(() => !!accessToken.value && !!user.value)
  const role = computed<UserRole | null>(() => user.value?.role ?? null)
  const isEmployee = computed(() => role.value === 'employee')
  const isModerator = computed(() => role.value === 'moderator' || role.value === 'admin')
  const isAdmin = computed(() => role.value === 'admin')

  function setTokens(access: string, refresh: string) {
    accessToken.value = access
    sessionStorage.setItem('refresh_token', refresh)
  }

  function setUser(u: UserResponse) {
    user.value = u
  }

  function getRefreshToken(): string | null {
    return sessionStorage.getItem('refresh_token')
  }

  function logout() {
    user.value = null
    accessToken.value = null
    sessionStorage.removeItem('refresh_token')
  }

  return {
    user,
    accessToken,
    isAuthenticated,
    role,
    isEmployee,
    isModerator,
    isAdmin,
    setTokens,
    setUser,
    getRefreshToken,
    logout,
  }
})
