import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { authApi } from '@/api/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/pages/LoginPage.vue'),
      meta: { public: true },
    },
    {
      path: '/',
      redirect: '/chat',
    },
    {
      path: '/chat',
      name: 'chat',
      component: () => import('@/pages/ChatPage.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/chat/:sessionId',
      name: 'chat-session',
      component: () => import('@/pages/ChatPage.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/knowledge-base',
      name: 'knowledge-base',
      component: () => import('@/pages/KnowledgeBasePage.vue'),
      meta: { requiresAuth: true, requiresModerator: true },
    },
    {
      path: '/actions/history',
      name: 'action-history',
      component: () => import('@/pages/ActionHistoryPage.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/settings',
      name: 'settings',
      component: () => import('@/pages/SettingsPage.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/chat',
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  const ui = useUiStore()

  if (to.meta.public) {
    if (auth.isAuthenticated) return '/chat'
    return true
  }

  if (!auth.isAuthenticated) {
    const refreshToken = auth.getRefreshToken()
    if (refreshToken) {
      try {
        const { data: tokens } = await authApi.refresh(refreshToken)
        auth.setTokens(tokens.access_token, tokens.refresh_token)
        const { data: user } = await authApi.me()
        auth.setUser(user)
      } catch {
        auth.logout()
        return { name: 'login', query: { redirect: to.fullPath } }
      }
    } else {
      return { name: 'login', query: { redirect: to.fullPath } }
    }
  }

  if (to.meta.requiresModerator && auth.isEmployee) {
    ui.addToast({ type: 'warning', message: 'You don\'t have access to the Knowledge Base.' })
    return '/chat'
  }

  return true
})

export default router
