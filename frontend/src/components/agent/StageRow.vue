<script setup lang="ts">
import { computed } from 'vue'
import { Check, AlertTriangle, Loader2, Circle } from 'lucide-vue-next'
import type { PipelineStage } from '@/types'

const props = defineProps<{ stage: PipelineStage }>()

const statusConfig = computed(() => {
  switch (props.stage.status) {
    case 'active':
      return {
        icon: Loader2,
        iconClass: 'text-accent animate-spin',
        labelClass: 'text-accent font-medium',
        rowClass: 'bg-accent/5',
      }
    case 'completed':
      return {
        icon: Check,
        iconClass: 'text-success',
        labelClass: 'text-text-secondary',
        rowClass: '',
      }
    case 'failed':
      return {
        icon: AlertTriangle,
        iconClass: 'text-warning',
        labelClass: 'text-warning',
        rowClass: 'bg-warning/5',
      }
    default: // pending
      return {
        icon: Circle,
        iconClass: 'text-text-muted',
        labelClass: 'text-text-muted',
        rowClass: '',
      }
  }
})
</script>

<template>
  <div
    class="flex items-center gap-2.5 px-3 py-1.5 rounded-lg transition-all duration-200"
    :class="statusConfig.rowClass"
    :aria-label="`Pipeline stage: ${stage.label} — ${stage.status}`"
  >
    <component
      :is="statusConfig.icon"
      class="w-3.5 h-3.5 shrink-0 transition-all"
      :class="statusConfig.iconClass"
      aria-hidden="true"
    />
    <span
      class="flex-1 text-xs transition-colors"
      :class="statusConfig.labelClass"
    >
      {{ stage.label }}
    </span>
    <span
      v-if="stage.latencyMs != null"
      class="text-[10px] text-text-muted tabular-nums"
      :aria-label="`Completed in ${stage.latencyMs}ms`"
    >
      {{ stage.latencyMs }}ms
    </span>
  </div>
</template>
