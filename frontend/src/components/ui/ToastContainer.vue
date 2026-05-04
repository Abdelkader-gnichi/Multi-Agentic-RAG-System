<script setup lang="ts">
import { useUiStore } from '@/stores/ui'
import { CheckCircle, XCircle, AlertTriangle, Info, X } from 'lucide-vue-next'

const ui = useUiStore()

const iconMap = {
  success: CheckCircle,
  error: XCircle,
  warning: AlertTriangle,
  info: Info,
}

const colorMap = {
  success: 'border-success text-success',
  error: 'border-danger text-danger',
  warning: 'border-warning text-warning',
  info: 'border-info text-info',
}
</script>

<template>
  <Teleport to="body">
    <div
      class="fixed top-4 right-4 z-50 flex flex-col gap-2 w-80 max-w-[calc(100vw-2rem)]"
      aria-live="polite"
      aria-label="Notifications"
    >
      <TransitionGroup
        enter-active-class="transition-all duration-300 ease-out"
        enter-from-class="opacity-0 translate-x-4"
        enter-to-class="opacity-100 translate-x-0"
        leave-active-class="transition-all duration-200 ease-in"
        leave-from-class="opacity-100 translate-x-0"
        leave-to-class="opacity-0 translate-x-4"
      >
        <div
          v-for="toast in ui.toasts"
          :key="toast.id"
          class="flex items-start gap-3 p-3 rounded-xl bg-bg-surface border shadow-lg"
          :class="colorMap[toast.type]"
          role="alert"
        >
          <component
            :is="iconMap[toast.type]"
            class="w-4 h-4 mt-0.5 shrink-0"
            aria-hidden="true"
          />
          <p class="flex-1 text-sm text-text-primary leading-snug">{{ toast.message }}</p>
          <button
            class="shrink-0 text-text-muted hover:text-text-primary transition-colors"
            :aria-label="`Dismiss: ${toast.message}`"
            @click="ui.removeToast(toast.id)"
          >
            <X class="w-4 h-4" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>
