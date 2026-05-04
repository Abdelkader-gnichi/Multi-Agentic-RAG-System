<script setup lang="ts">
import { AlertTriangle } from 'lucide-vue-next'

defineProps<{
  open: boolean
  title: string
  description: string
  confirmLabel?: string
  cancelLabel?: string
  danger?: boolean
}>()

const emit = defineEmits<{
  confirm: []
  cancel: []
}>()
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition-all duration-200"
      enter-from-class="opacity-0"
      enter-to-class="opacity-100"
      leave-active-class="transition-all duration-150"
      leave-from-class="opacity-100"
      leave-to-class="opacity-0"
    >
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
        role="dialog"
        aria-modal="true"
        :aria-labelledby="`dialog-title-${title}`"
        @click.self="emit('cancel')"
      >
        <Transition
          enter-active-class="transition-all duration-200"
          enter-from-class="opacity-0 scale-95"
          enter-to-class="opacity-100 scale-100"
        >
          <div
            v-if="open"
            class="bg-bg-surface border border-bg-border rounded-2xl p-6 w-full max-w-md shadow-2xl"
          >
            <div class="flex items-start gap-4">
              <div
                v-if="danger"
                class="p-2 rounded-lg bg-danger/10 text-danger shrink-0"
              >
                <AlertTriangle class="w-5 h-5" aria-hidden="true" />
              </div>
              <div class="flex-1">
                <h2
                  :id="`dialog-title-${title}`"
                  class="text-base font-semibold text-text-primary mb-2"
                >
                  {{ title }}
                </h2>
                <p class="text-sm text-text-secondary leading-relaxed">{{ description }}</p>
              </div>
            </div>
            <div class="flex justify-end gap-3 mt-6">
              <button
                class="btn-ghost"
                @click="emit('cancel')"
              >
                {{ cancelLabel ?? 'Cancel' }}
              </button>
              <button
                class="btn-primary"
                :class="danger ? 'bg-danger hover:bg-danger/90 active:bg-danger/80' : ''"
                @click="emit('confirm')"
              >
                {{ confirmLabel ?? 'Confirm' }}
              </button>
            </div>
          </div>
        </Transition>
      </div>
    </Transition>
  </Teleport>
</template>
