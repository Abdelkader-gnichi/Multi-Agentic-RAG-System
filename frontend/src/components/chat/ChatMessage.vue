<script setup lang="ts">
import { ref, computed } from 'vue'
import { RotateCcw, Copy, ThumbsUp, ThumbsDown, Zap, AlertTriangle } from 'lucide-vue-next'
import type { ChatMessage } from '@/types'
import { colors } from '@/assets/colors'
import CitationCard from './CitationCard.vue'
import StreamCursor from './StreamCursor.vue'

const props = defineProps<{ message: ChatMessage }>()
const emit = defineEmits<{ regenerate: []; copy: [] }>()

const domainColors = colors.domain
const highlightedCitation = ref<number | null>(null)

const domainColor = computed<string | undefined>(() =>
  props.message.domain ? domainColors[props.message.domain as keyof typeof domainColors] : undefined,
)

const confidenceLabel = computed(() => {
  const c = props.message.confidence
  if (c == null) return null
  return `${Math.round(c * 100)}%`
})

function copyToClipboard() {
  navigator.clipboard.writeText(props.message.content)
  emit('copy')
}

// Simple markdown → HTML (bold, inline code, line breaks only)
const renderedContent = computed(() => {
  let html = props.message.content
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code class="font-mono bg-bg-raised px-1 rounded text-[0.85em]">$1</code>')
    .replace(/\[(\d+)\]/g, (_, n) =>
      `<button class="inline-flex items-center justify-center w-4 h-4 rounded text-[10px] font-bold bg-accent/20 text-accent hover:bg-accent/30 transition-colors citation-ref" data-index="${n}">[${n}]</button>`)
    .replace(/\n/g, '<br />')
  return html
})

function handleContentClick(e: MouseEvent) {
  const target = e.target as HTMLElement
  if (target.classList.contains('citation-ref')) {
    const idx = Number(target.dataset.index)
    highlightedCitation.value = highlightedCitation.value === idx ? null : idx
  }
}
</script>

<template>
  <!-- User message -->
  <div v-if="message.role === 'user'" class="flex justify-end mb-4 animate-fade-in">
    <div class="max-w-[75%] lg:max-w-[60%]">
      <div class="bg-bg-raised rounded-2xl rounded-tr-sm px-4 py-3 text-sm text-text-primary leading-relaxed">
        {{ message.content }}
      </div>
      <p class="text-[10px] text-text-muted text-right mt-1 pr-1">
        {{ new Date(message.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }}
      </p>
    </div>
  </div>

  <!-- Assistant message -->
  <div v-else class="flex gap-3 mb-4 animate-fade-in">
    <!-- Avatar -->
    <div
      class="w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold shrink-0 mt-0.5"
      :style="(domainColor ? { backgroundColor: `${domainColor}20`, color: domainColor } : {}) as Record<string, string>"
      :class="!domainColor ? 'bg-accent/20 text-accent' : ''"
      aria-hidden="true"
    >
      AI
    </div>

    <div class="flex-1 min-w-0">
      <!-- Header badges -->
      <div class="flex flex-wrap items-center gap-2 mb-2">
        <span
          v-if="message.domain && domainColor"
          class="badge text-[11px]"
          :style="{ backgroundColor: `${domainColor}20`, color: domainColor } as Record<string, string>"
        >
          ● {{ message.domain.charAt(0).toUpperCase() + message.domain.slice(1) }}
        </span>
        <span
          v-if="message.cache_hit"
          class="badge bg-warning/20 text-warning gap-1"
        >
          <Zap class="w-2.5 h-2.5" aria-hidden="true" />
          From cache
        </span>
        <span
          v-else-if="confidenceLabel"
          class="badge bg-bg-raised text-text-secondary"
        >
          {{ confidenceLabel }} confidence
        </span>
        <span
          v-if="message.domain === 'safety'"
          class="badge bg-danger/20 text-danger animate-pulse"
          aria-label="Urgent safety matter"
        >
          ⚠ URGENT
        </span>
      </div>

      <!-- Content -->
      <div
        class="text-sm text-text-primary leading-relaxed border-l-2 pl-3"
        :style="domainColor ? { borderColor: domainColor } : { borderColor: 'transparent' }"
      >
        <!-- Error state -->
        <div
          v-if="message.error"
          class="flex items-start gap-2 text-danger"
          role="alert"
        >
          <AlertTriangle class="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <div>
            <p>{{ message.error }}</p>
            <button
              class="text-xs text-accent hover:underline mt-1"
              @click="emit('regenerate')"
            >
              Try again
            </button>
          </div>
        </div>

        <!-- Normal content -->
        <template v-else>
          <div
            class="prose-sm"
            v-html="renderedContent"
            @click="handleContentClick"
          />
          <StreamCursor v-if="message.isStreaming" />
        </template>
      </div>

      <!-- Citations -->
      <CitationCard
        v-if="message.citations?.length"
        :citations="message.citations"
        :highlighted-index="highlightedCitation"
      />

      <!-- Action buttons (only when done) -->
      <div
        v-if="!message.isStreaming && !message.error"
        class="flex items-center gap-1 mt-2"
      >
        <button
          class="btn-ghost text-[11px] px-2 py-1 gap-1"
          aria-label="Copy message"
          @click="copyToClipboard"
        >
          <Copy class="w-3 h-3" aria-hidden="true" /> Copy
        </button>
        <button
          class="btn-ghost text-[11px] px-2 py-1 gap-1"
          aria-label="Regenerate response"
          @click="emit('regenerate')"
        >
          <RotateCcw class="w-3 h-3" aria-hidden="true" /> Regenerate
        </button>
        <button class="btn-ghost text-[11px] px-2 py-1" aria-label="Good response">
          <ThumbsUp class="w-3 h-3" aria-hidden="true" />
        </button>
        <button class="btn-ghost text-[11px] px-2 py-1" aria-label="Bad response">
          <ThumbsDown class="w-3 h-3" aria-hidden="true" />
        </button>
      </div>
    </div>
  </div>
</template>
