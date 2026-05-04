<script setup lang="ts">
import { ref } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import type { RetrievalStats } from '@/stores/agent'

const props = defineProps<{ stats: RetrievalStats }>()
const expanded = ref(true)

const maxChunks = Math.max(
  props.stats.denseCount,
  props.stats.sparseCount,
  props.stats.fusedCount,
) as number
</script>

<template>
  <div class="mt-2">
    <button
      class="w-full flex items-center justify-between px-3 py-1 text-left"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <span class="text-[10px] uppercase tracking-widest font-semibold text-text-muted">
        Retrieval Details
      </span>
      <ChevronDown
        class="w-3 h-3 text-text-muted transition-transform"
        :class="expanded ? 'rotate-180' : ''"
        aria-hidden="true"
      />
    </button>

    <Transition
      enter-active-class="transition-all duration-200"
      enter-from-class="opacity-0 -translate-y-1"
      enter-to-class="opacity-100 translate-y-0"
    >
      <div v-if="expanded" class="px-3 pb-2 space-y-1.5">
        <div
          v-for="[label, count] in ([
            ['Dense (pgvector)', stats.denseCount],
            ['Sparse (BM25)', stats.sparseCount],
            ['After RRF fusion', stats.fusedCount],
            ['After re-ranking', stats.rerankedCount],
            ['Final context', stats.finalCount],
          ] as [string, number][])"
          :key="label"
          class="flex items-center gap-2"
        >
          <span class="text-[11px] text-text-secondary w-28 shrink-0">{{ label }}</span>
          <div class="flex-1 h-1.5 bg-bg-raised rounded-full overflow-hidden">
            <div
              class="h-full rounded-full bg-accent transition-all duration-500"
              :style="{ width: maxChunks > 0 ? `${(count / maxChunks) * 100}%` : '0%' }"
              :aria-label="`${label}: ${count} chunks`"
            />
          </div>
          <span class="text-[11px] tabular-nums text-text-secondary w-6 text-right">{{ count }}</span>
        </div>
      </div>
    </Transition>
  </div>
</template>
