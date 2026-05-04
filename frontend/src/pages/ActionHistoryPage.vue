<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Zap, Mail, Calendar, Users, Wrench, ChevronDown, ChevronUp } from 'lucide-vue-next'
import { actionsApi } from '@/api/actions'
import { useUiStore } from '@/stores/ui'
import ThreeColumnLayout from '@/components/layout/ThreeColumnLayout.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import type { ActionLogOut } from '@/types'

const ui = useUiStore()
const actions = ref<ActionLogOut[]>([])
const isLoading = ref(true)
const expandedId = ref<string | null>(null)

const actionIcons: Record<string, typeof Mail> = {
  email: Mail,
  book_leave: Calendar,
  schedule_meeting: Users,
  report_machine_failure: Wrench,
}

const actionLabels: Record<string, string> = {
  email: 'Email',
  book_leave: 'Leave Request',
  schedule_meeting: 'Meeting',
  report_machine_failure: 'Machine Failure',
}

const statusColors: Record<string, string> = {
  success: 'bg-success/20 text-success',
  failure: 'bg-danger/20 text-danger',
  error:   'bg-danger/20 text-danger',
  pending: 'bg-warning/20 text-warning',
}

onMounted(async () => {
  try {
    const { data } = await actionsApi.getHistory(100)
    actions.value = data
  } catch {
    ui.addToast({ type: 'error', message: 'Failed to load action history.' })
  } finally {
    isLoading.value = false
  }
})

function formatDate(iso: string) {
  return new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })
}

function toggleExpand(id: string) {
  expandedId.value = expandedId.value === id ? null : id
}
</script>

<template>
  <ThreeColumnLayout>
    <template #default>
      <div class="flex-1 overflow-y-auto">
        <div class="max-w-4xl mx-auto px-4 md:px-6 py-6">
          <!-- Header -->
          <div class="flex items-center justify-between mb-6">
            <div>
              <h1 class="text-xl font-semibold text-text-primary flex items-center gap-2">
                <Zap class="w-5 h-5 text-accent" aria-hidden="true" /> Action History
              </h1>
              <p class="text-sm text-text-secondary mt-0.5">Actions performed on your behalf by the AI</p>
            </div>
          </div>

          <!-- Loading -->
          <div v-if="isLoading" class="space-y-3" aria-busy="true" aria-label="Loading action history">
            <SkeletonBlock v-for="i in 5" :key="i" height="4rem" class="rounded-xl" />
          </div>

          <!-- Empty state -->
          <div
            v-else-if="actions.length === 0"
            class="flex flex-col items-center justify-center py-20 text-center"
          >
            <Zap class="w-10 h-10 text-text-muted mb-3" aria-hidden="true" />
            <p class="text-text-secondary">No actions yet</p>
            <p class="text-sm text-text-muted mt-1">Actions taken by the AI appear here</p>
          </div>

          <!-- Table -->
          <div v-else class="space-y-2" role="list">
            <div
              v-for="action in actions"
              :key="action.id"
              class="card p-0 overflow-hidden"
              role="listitem"
            >
              <button
                class="w-full flex items-center gap-4 px-4 py-3 text-left hover:bg-bg-raised transition-colors"
                :aria-expanded="expandedId === action.id"
                @click="toggleExpand(action.id)"
              >
                <!-- Icon -->
                <div class="p-2 rounded-lg bg-bg-raised shrink-0">
                  <component
                    :is="actionIcons[action.action_type] ?? Zap"
                    class="w-4 h-4 text-accent"
                    aria-hidden="true"
                  />
                </div>

                <!-- Type + summary -->
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-medium text-text-primary">
                    {{ actionLabels[action.action_type] ?? action.action_type }}
                  </p>
                  <p v-if="action.result_summary" class="text-xs text-text-secondary truncate mt-0.5">
                    {{ action.result_summary }}
                  </p>
                </div>

                <!-- Status badge -->
                <span
                  class="badge shrink-0"
                  :class="statusColors[action.status]"
                >
                  {{ action.status === 'success' ? '✓ Success' : action.status }}
                </span>

                <!-- Date -->
                <span class="text-xs text-text-muted shrink-0 hidden sm:block">
                  {{ formatDate(action.created_at) }}
                </span>

                <component
                  :is="expandedId === action.id ? ChevronUp : ChevronDown"
                  class="w-4 h-4 text-text-muted shrink-0"
                  aria-hidden="true"
                />
              </button>

              <!-- Expanded detail -->
              <Transition
                enter-active-class="transition-all duration-200"
                enter-from-class="opacity-0 max-h-0"
                enter-to-class="opacity-100 max-h-40"
              >
                <div
                  v-if="expandedId === action.id"
                  class="px-4 pb-4 pt-2 border-t border-bg-border bg-bg-raised/50 space-y-2 text-xs"
                >
                  <div class="grid grid-cols-2 gap-x-4 gap-y-1.5">
                    <p class="text-text-secondary">Reference: <span class="text-text-primary font-mono">{{ action.reference_id ?? '—' }}</span></p>
                    <p class="text-text-secondary">Latency: <span class="text-text-primary">{{ action.latency_ms != null ? `${action.latency_ms}ms` : '—' }}</span></p>
                    <p class="text-text-secondary">Date: <span class="text-text-primary">{{ formatDate(action.created_at) }}</span></p>
                  </div>
                </div>
              </Transition>
            </div>
          </div>
        </div>
      </div>
    </template>
    <template #agent-panel>
      <div class="flex-1" />
    </template>
  </ThreeColumnLayout>
</template>
