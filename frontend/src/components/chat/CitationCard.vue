<script setup lang="ts">
import { ref } from 'vue'
import { FileText, ChevronDown, ChevronUp } from 'lucide-vue-next'
import type { Citation } from '@/types'

defineProps<{
  citations: Citation[]
  highlightedIndex?: number | null
}>()

const expanded = ref(false)
</script>

<template>
  <div
    v-if="citations.length"
    class="mt-3 border border-bg-border rounded-xl overflow-hidden text-xs"
    aria-label="Source citations"
  >
    <!-- Header -->
    <button
      class="w-full flex items-center justify-between px-3 py-2 bg-bg-raised hover:bg-bg-border/50
             transition-colors text-left"
      :aria-expanded="expanded"
      aria-controls="citations-list"
      @click="expanded = !expanded"
    >
      <span class="font-medium text-text-secondary">
        {{ citations.length }} source{{ citations.length > 1 ? 's' : '' }}
      </span>
      <component
        :is="expanded ? ChevronUp : ChevronDown"
        class="w-3.5 h-3.5 text-text-muted"
        aria-hidden="true"
      />
    </button>

    <!-- List -->
    <Transition
      enter-active-class="transition-all duration-200"
      enter-from-class="opacity-0 max-h-0"
      enter-to-class="opacity-100 max-h-96"
      leave-active-class="transition-all duration-150"
      leave-from-class="opacity-100 max-h-96"
      leave-to-class="opacity-0 max-h-0"
    >
      <ul
        v-if="expanded"
        id="citations-list"
        class="divide-y divide-bg-border"
      >
        <li
          v-for="citation in citations"
          :key="citation.index"
          class="px-3 py-2.5 transition-colors"
          :class="highlightedIndex === citation.index
            ? 'bg-accent/10 border-l-2 border-accent'
            : 'hover:bg-bg-raised'"
        >
          <div class="flex items-start gap-2">
            <span
              class="inline-flex items-center justify-center w-4 h-4 rounded bg-bg-border
                     text-[10px] font-semibold text-text-secondary shrink-0 mt-0.5"
              aria-hidden="true"
            >
              {{ citation.index }}
            </span>
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-1.5 mb-1">
                <FileText class="w-3 h-3 text-text-muted shrink-0" aria-hidden="true" />
                <span class="font-medium text-text-primary truncate">
                  {{ citation.document_title }}
                </span>
                <span class="text-text-muted shrink-0">· chunk {{ citation.chunk_id.slice(0, 6) }}</span>
              </div>
              <p class="text-text-secondary font-mono text-[11px] leading-relaxed line-clamp-3 bg-bg-raised px-2 py-1 rounded">
                "{{ citation.span_text }}"
              </p>
            </div>
          </div>
        </li>
      </ul>
    </Transition>
  </div>
</template>
