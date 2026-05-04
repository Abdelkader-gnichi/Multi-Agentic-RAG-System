<script setup lang="ts">
import { ref } from 'vue'
import { CheckCircle, AlertTriangle, ChevronDown } from 'lucide-vue-next'
import type { ReflectionIteration } from '@/stores/agent'

defineProps<{ reflections: ReflectionIteration[] }>()

const expandedIdx = ref<number | null>(null)
</script>

<template>
  <div v-if="reflections.length" class="mt-2">
    <p class="text-[10px] uppercase tracking-widest font-semibold text-text-muted mb-1.5 px-3">
      Self-Reflection
    </p>
    <div class="space-y-1">
      <div
        v-for="(r, idx) in reflections"
        :key="idx"
        class="rounded-lg border transition-all"
        :class="r.needsRetry ? 'border-warning/30 bg-warning/5' : 'border-success/30 bg-success/5'"
      >
        <button
          class="w-full flex items-center gap-2.5 px-3 py-1.5 text-left"
          :aria-expanded="expandedIdx === idx"
          @click="expandedIdx = expandedIdx === idx ? null : idx"
        >
          <component
            :is="r.needsRetry ? AlertTriangle : CheckCircle"
            class="w-3.5 h-3.5 shrink-0"
            :class="r.needsRetry ? 'text-warning' : 'text-success'"
            aria-hidden="true"
          />
          <span class="flex-1 text-xs" :class="r.needsRetry ? 'text-warning' : 'text-success'">
            Iteration {{ r.iteration }}/{{ r.maxIterations }}
          </span>
          <span class="text-[10px] tabular-nums text-text-secondary">
            Score: {{ r.score.toFixed(2) }}
          </span>
          <ChevronDown
            class="w-3 h-3 text-text-muted transition-transform"
            :class="expandedIdx === idx ? 'rotate-180' : ''"
            aria-hidden="true"
          />
        </button>
        <div v-if="expandedIdx === idx && r.feedback" class="px-3 pb-2">
          <p class="text-[11px] text-text-secondary leading-relaxed">{{ r.feedback }}</p>
          <span
            v-if="r.safetyWeighted"
            class="inline-block mt-1 text-[10px] text-danger bg-danger/10 px-1.5 py-0.5 rounded"
          >
            ⚠ Safety weighted 3×
          </span>
        </div>
      </div>
    </div>
  </div>
</template>
