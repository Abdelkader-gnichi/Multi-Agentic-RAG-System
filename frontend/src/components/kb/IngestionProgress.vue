<script setup lang="ts">
import { computed } from 'vue'
import { Check, Loader2, AlertTriangle } from 'lucide-vue-next'
import type { IngestionJobResponse } from '@/types'

const props = defineProps<{ job: IngestionJobResponse; fileName: string }>()

const STAGES = [
  { id: 'uploading',   label: 'File uploaded' },
  { id: 'extracting',  label: 'Text extracted' },
  { id: 'chunking',    label: 'Chunking' },
  { id: 'enriching',   label: 'Enrichment (tags, summaries)' },
  { id: 'embedding',   label: 'Embedding' },
  { id: 'indexing',    label: 'Indexing (PostgreSQL + ES)' },
]

const STAGE_ORDER = STAGES.map(s => s.id)

const currentStageIdx = computed(() => {
  if (props.job.status === 'completed') return STAGES.length
  if (props.job.status === 'failed') return -1
  const idx = STAGE_ORDER.indexOf(props.job.stage ?? '')
  return idx >= 0 ? idx : 0
})

function stageStatus(idx: number): 'completed' | 'active' | 'pending' | 'failed' {
  if (props.job.status === 'failed') return idx === currentStageIdx.value ? 'failed' : idx < currentStageIdx.value ? 'completed' : 'pending'
  if (idx < currentStageIdx.value) return 'completed'
  if (idx === currentStageIdx.value) return props.job.status === 'completed' ? 'completed' : 'active'
  return 'pending'
}
</script>

<template>
  <div>
    <div class="flex items-center gap-2 mb-4">
      <p class="text-sm font-medium text-text-primary truncate flex-1">
        Ingesting: <span class="text-accent">{{ fileName }}</span>
      </p>
      <span
        v-if="job.status === 'completed'"
        class="badge bg-success/20 text-success"
      >
        Complete
      </span>
      <span
        v-else-if="job.status === 'failed'"
        class="badge bg-danger/20 text-danger"
      >
        Failed
      </span>
    </div>

    <div class="space-y-1">
      <div
        v-for="(stage, idx) in STAGES"
        :key="stage.id"
        class="flex items-center gap-2.5 px-2 py-1.5 rounded-lg"
        :class="stageStatus(idx) === 'active' ? 'bg-accent/5' : ''"
      >
        <component
          :is="stageStatus(idx) === 'completed' ? Check
             : stageStatus(idx) === 'active' ? Loader2
             : stageStatus(idx) === 'failed' ? AlertTriangle
             : 'span'"
          class="w-3.5 h-3.5 shrink-0"
          :class="{
            'text-success': stageStatus(idx) === 'completed',
            'text-accent animate-spin': stageStatus(idx) === 'active',
            'text-danger': stageStatus(idx) === 'failed',
            'w-3.5 h-3.5 rounded-full border border-bg-border': stageStatus(idx) === 'pending',
          }"
          aria-hidden="true"
        />
        <span
          class="flex-1 text-xs"
          :class="{
            'text-success': stageStatus(idx) === 'completed',
            'text-accent font-medium': stageStatus(idx) === 'active',
            'text-danger': stageStatus(idx) === 'failed',
            'text-text-muted': stageStatus(idx) === 'pending',
          }"
        >
          {{ stage.label }}
        </span>
        <!-- Progress for chunking stage -->
        <span
          v-if="stageStatus(idx) === 'active' && job.total_chunks && job.processed_chunks"
          class="text-[11px] text-text-muted tabular-nums"
        >
          {{ job.processed_chunks }}/{{ job.total_chunks }}
        </span>
      </div>
    </div>

    <!-- Progress bar for chunking -->
    <div
      v-if="job.total_chunks && job.processed_chunks && job.status === 'processing'"
      class="mt-3 h-1 bg-bg-raised rounded-full overflow-hidden"
    >
      <div
        class="h-full bg-accent rounded-full transition-all duration-500"
        :style="{ width: `${(job.processed_chunks / job.total_chunks) * 100}%` }"
        :aria-label="`Processing: ${job.processed_chunks} of ${job.total_chunks} chunks`"
      />
    </div>

    <p v-if="job.error_message" class="mt-3 text-xs text-danger" role="alert">
      {{ job.error_message }}
    </p>
  </div>
</template>
