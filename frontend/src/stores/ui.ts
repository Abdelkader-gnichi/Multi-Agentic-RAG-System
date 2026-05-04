import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface Toast {
  id: string
  type: 'success' | 'error' | 'warning' | 'info'
  message: string
  duration?: number
}

export const useUiStore = defineStore('ui', () => {
  const theme = ref<'dark' | 'light'>('dark')
  const sidebarOpen = ref(true)
  const agentPanelOpen = ref(true)
  const toasts = ref<Toast[]>([])

  function setTheme(t: 'dark' | 'light') {
    theme.value = t
    const html = document.documentElement
    if (t === 'light') {
      html.classList.add('light')
      html.classList.remove('dark')
    } else {
      html.classList.remove('light')
      html.classList.add('dark')
    }
    localStorage.setItem('theme', t)
  }

  function initTheme() {
    const saved = localStorage.getItem('theme') as 'dark' | 'light' | null
    if (saved) {
      setTheme(saved)
    } else {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      setTheme(prefersDark ? 'dark' : 'light')
    }
  }

  function toggleTheme() {
    setTheme(theme.value === 'dark' ? 'light' : 'dark')
  }

  function toggleSidebar() {
    sidebarOpen.value = !sidebarOpen.value
  }

  function toggleAgentPanel() {
    agentPanelOpen.value = !agentPanelOpen.value
    localStorage.setItem('agentPanelOpen', String(agentPanelOpen.value))
  }

  function initAgentPanel() {
    const saved = localStorage.getItem('agentPanelOpen')
    if (saved !== null) agentPanelOpen.value = saved === 'true'
  }

  function addToast(toast: Omit<Toast, 'id'>) {
    const id = crypto.randomUUID()
    const duration = toast.duration ?? 5000
    toasts.value.push({ ...toast, id })
    if (duration > 0) {
      setTimeout(() => removeToast(id), duration)
    }
    // Max 3 toasts
    if (toasts.value.length > 3) toasts.value.shift()
    return id
  }

  function removeToast(id: string) {
    const idx = toasts.value.findIndex(t => t.id === id)
    if (idx !== -1) toasts.value.splice(idx, 1)
  }

  return {
    theme,
    sidebarOpen,
    agentPanelOpen,
    toasts,
    setTheme,
    initTheme,
    toggleTheme,
    toggleSidebar,
    toggleAgentPanel,
    initAgentPanel,
    addToast,
    removeToast,
  }
})
