<script setup lang="ts">
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  Hexagon, Plus, MessageSquare, Zap, BookOpen,
  Settings, LogOut, X,
} from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { useChatStore } from '@/stores/chat'
import { useAuth } from '@/composables/useAuth'
import { chatApi } from '@/api/chat'
import ThemeToggle from './ThemeToggle.vue'
import SystemHealthDot from './SystemHealthDot.vue'
import type { Domain } from '@/types'
import { colors } from '@/assets/colors'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const ui = useUiStore()
const chatStore = useChatStore()
const { logout } = useAuth()

const props = defineProps<{ mobile?: boolean }>()
const emit = defineEmits<{ close: [] }>()

const navItems = computed(() => [
  { name: 'Chat',            icon: MessageSquare, to: '/chat',             visible: true },
  { name: 'Action History',  icon: Zap,           to: '/actions/history',  visible: true },
  { name: 'Knowledge Base',  icon: BookOpen,      to: '/knowledge-base',   visible: auth.isModerator },
  { name: 'Settings',        icon: Settings,      to: '/settings',         visible: true },
])

const domainColors: Record<Domain, string> = {
  hr:          colors.domain.hr,
  safety:      colors.domain.safety,
  maintenance: colors.domain.maintenance,
  onboarding:  colors.domain.onboarding,
  action:      colors.domain.action,
  general:     colors.domain.general,
}

// Group sessions by date
const groupedSessions = computed(() => {
  const now = new Date()
  const today = now.toDateString()
  const yesterday = new Date(now.getTime() - 86400000).toDateString()
  const weekAgo = new Date(now.getTime() - 7 * 86400000)

  const groups: Record<string, typeof chatStore.sessionList> = {
    'Today': [],
    'Yesterday': [],
    'Last 7 Days': [],
    'Older': [],
  }

  for (const s of chatStore.sessionList) {
    const d = new Date(s.last_message_at).toDateString()
    if (d === today) groups['Today'].push(s)
    else if (d === yesterday) groups['Yesterday'].push(s)
    else if (new Date(s.last_message_at) >= weekAgo) groups['Last 7 Days'].push(s)
    else groups['Older'].push(s)
  }

  return Object.entries(groups).filter(([, items]) => items.length > 0)
})

function formatRelative(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  return `${Math.floor(hrs / 24)}d ago`
}

async function startNewChat() {
  await router.push('/chat')
  if (props.mobile) emit('close')
}

async function openSession(sessionId: string) {
  await router.push(`/chat/${sessionId}`)
  if (props.mobile) emit('close')
}

async function deleteSession(sessionId: string) {
  try {
    await chatApi.deleteConversation(sessionId)
    chatStore.removeSession(sessionId)
    if (route.params.sessionId === sessionId) {
      await router.push('/chat')
    }
  } catch {
    ui.addToast({ type: 'error', message: 'Failed to delete conversation.' })
  }
}

const roleLabel: Record<string, string> = {
  employee: 'Employee',
  moderator: 'Moderator',
  admin: 'Admin',
}

const roleColor: Record<string, string> = {
  employee:  'bg-domain-general/20 text-domain-general',
  moderator: 'bg-accent/20 text-accent',
  admin:     'bg-domain-action/20 text-domain-action',
}
</script>

<template>
  <aside
    class="flex flex-col h-full bg-bg-surface border-r border-bg-border"
    aria-label="Main navigation"
  >
    <!-- Header -->
    <div class="flex items-center justify-between px-4 py-3 border-b border-bg-border shrink-0">
      <div class="flex items-center gap-2.5">
        <div class="p-1.5 rounded-lg bg-accent/10 ring-1 ring-accent/20">
          <Hexagon class="w-5 h-5 text-accent" aria-hidden="true" />
        </div>
        <span class="font-semibold text-text-primary tracking-tight">NexusRAG</span>
      </div>
      <div class="flex items-center gap-1">
        <ThemeToggle />
        <button
          v-if="mobile"
          class="btn-ghost p-2"
          aria-label="Close sidebar"
          @click="emit('close')"
        >
          <X class="w-4 h-4" aria-hidden="true" />
        </button>
      </div>
    </div>

    <!-- New Chat -->
    <div class="px-3 py-3 shrink-0">
      <button
        class="btn-primary w-full py-2"
        @click="startNewChat"
      >
        <Plus class="w-4 h-4" aria-hidden="true" />
        New Chat
      </button>
    </div>

    <!-- Nav items -->
    <nav class="px-2 space-y-0.5 shrink-0" aria-label="Primary navigation">
      <template v-for="item in navItems" :key="item.to">
        <RouterLink
          v-if="item.visible"
          :to="item.to"
          class="sidebar-nav-item"
          :class="{ active: route.path.startsWith(item.to) }"
          :aria-current="route.path.startsWith(item.to) ? 'page' : undefined"
          @click="mobile && emit('close')"
        >
          <component :is="item.icon" class="w-4 h-4 shrink-0" aria-hidden="true" />
          {{ item.name }}
        </RouterLink>
      </template>
    </nav>

    <div class="mx-3 my-2 border-t border-bg-border shrink-0" />

    <!-- Conversation list -->
    <div class="flex-1 overflow-y-auto px-2 space-y-3 pb-2 min-h-0">
      <div
        v-for="[group, sessions] in groupedSessions"
        :key="group"
      >
        <p class="text-[10px] font-semibold uppercase tracking-widest text-text-muted px-2 py-1">
          {{ group }}
        </p>
        <div class="space-y-0.5">
          <div
            v-for="session in sessions"
            :key="session.session_id"
            class="group flex items-center gap-2 px-2 py-1.5 rounded-lg cursor-pointer
                   hover:bg-bg-raised transition-colors"
            :class="route.params.sessionId === session.session_id
              ? 'bg-accent/10 border-l-2 border-accent'
              : ''"
            :aria-label="`Open conversation: ${session.title}`"
            role="button"
            tabindex="0"
            @click="openSession(session.session_id)"
            @keydown.enter="openSession(session.session_id)"
          >
            <!-- Domain dot -->
            <span
              class="w-1.5 h-1.5 rounded-full shrink-0"
              :style="{ backgroundColor: session.domain ? domainColors[session.domain as Domain] : '#4A5A7A' }"
              aria-hidden="true"
            />
            <span class="flex-1 text-xs text-text-secondary truncate group-hover:text-text-primary transition-colors">
              {{ session.title }}
            </span>
            <span class="text-[10px] text-text-muted shrink-0 group-hover:hidden">
              {{ formatRelative(session.last_message_at) }}
            </span>
            <button
              class="hidden group-hover:flex text-text-muted hover:text-danger transition-colors p-0.5 rounded"
              :aria-label="`Delete conversation: ${session.title}`"
              @click.stop="deleteSession(session.session_id)"
            >
              <X class="w-3 h-3" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>

      <!-- Empty state -->
      <div
        v-if="chatStore.sessionList.length === 0"
        class="flex flex-col items-center justify-center py-8 text-center"
      >
        <MessageSquare class="w-8 h-8 text-text-muted mb-2" aria-hidden="true" />
        <p class="text-xs text-text-muted">No conversations yet</p>
        <p class="text-xs text-text-muted">Start a new chat above</p>
      </div>
    </div>

    <!-- Footer -->
    <div class="px-3 py-3 border-t border-bg-border shrink-0 space-y-3">
      <SystemHealthDot />
      <div class="flex items-center gap-2">
        <div
          class="w-7 h-7 rounded-full bg-accent/20 flex items-center justify-center text-xs font-semibold text-accent shrink-0"
          aria-hidden="true"
        >
          {{ auth.user?.full_name?.charAt(0)?.toUpperCase() ?? auth.user?.email?.charAt(0)?.toUpperCase() ?? '?' }}
        </div>
        <div class="flex-1 min-w-0">
          <p class="text-xs font-medium text-text-primary truncate">
            {{ auth.user?.full_name ?? auth.user?.email }}
          </p>
          <div class="flex items-center gap-1 mt-0.5">
            <span
              class="badge text-[10px] px-1.5 py-0"
              :class="roleColor[auth.user?.role ?? 'employee']"
            >
              {{ roleLabel[auth.user?.role ?? 'employee'] }}
            </span>
            <span v-if="auth.user?.department" class="text-[10px] text-text-muted truncate">
              · {{ auth.user.department }}
            </span>
          </div>
        </div>
        <button
          class="btn-ghost p-1.5 shrink-0"
          aria-label="Sign out"
          @click="logout"
        >
          <LogOut class="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  </aside>
</template>
