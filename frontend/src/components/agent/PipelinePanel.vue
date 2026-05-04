<script setup lang="ts">
import { computed } from 'vue'
import { Minus, Zap, Activity } from 'lucide-vue-next'
import { useAgentStore } from '@/stores/agent'
import { useUiStore } from '@/stores/ui'
import { colors } from '@/assets/colors'
import StageRow from './StageRow.vue'
import RetrievalDetails from './RetrievalDetails.vue'
import ReflectionLog from './ReflectionLog.vue'
import type { Domain } from '@/types'

const agent = useAgentStore()
const ui = useUiStore()

const domainColors = colors.domain
const domainColor = computed(() =>
  agent.domain ? domainColors[agent.domain as Domain] : null,
)

const confidencePct = computed(() =>
  agent.confidence != null ? Math.round(agent.confidence * 100) : null,
)
</script>

<template>
  <div class="flex flex-col h-full bg-bg-surface">
    <!-- Panel Header -->
    <div class="flex items-center justify-between px-3 py-2.5 border-b border-bg-border shrink-0">
      <div class="flex items-center gap-2">
        <Activity class="w-3.5 h-3.5 text-accent shrink-0" aria-hidden="true" />
        <span class="text-xs font-semibold text-text-primary">Agent Activity</span>
      </div>
      <button
        class="btn-ghost p-1"
        aria-label="Collapse agent panel"
        @click="ui.toggleAgentPanel()"
      >
        <Minus class="w-3.5 h-3.5" aria-hidden="true" />
      </button>
    </div>

    <!-- Domain + Confidence -->
    <div
      v-if="agent.domain || agent.confidence != null"
      class="flex items-center gap-2 px-3 py-2 border-b border-bg-border shrink-0"
    >
      <span
        v-if="agent.domain"
        class="badge text-[11px]"
        :style="domainColor ? { backgroundColor: `${domainColor}20`, color: domainColor } : {}"
      >
        ● {{ agent.domain.charAt(0).toUpperCase() + agent.domain.slice(1) }}
      </span>
      <span
        v-if="agent.isUrgent"
        class="badge bg-danger/20 text-danger animate-pulse text-[11px]"
        aria-label="Urgent safety matter"
      >
        ⚠ URGENT
      </span>
      <span v-if="confidencePct != null" class="text-xs text-text-secondary ml-auto">
        {{ confidencePct }}% confidence
      </span>
    </div>

    <!-- Cache Hit State -->
    <div
      v-if="agent.cacheHit"
      class="flex items-center gap-2 px-3 py-3 bg-warning/5 border-b border-bg-border"
      aria-label="Answer served from semantic cache"
    >
      <Zap class="w-4 h-4 text-warning shrink-0" aria-hidden="true" />
      <div>
        <p class="text-xs font-medium text-warning">Answered from semantic cache</p>
        <p v-if="agent.cacheSimilarity != null" class="text-[11px] text-text-secondary">
          Similarity: {{ (agent.cacheSimilarity * 100).toFixed(0) }}% · Instant response
        </p>
      </div>
    </div>

    <!-- Scrollable content -->
    <div class="flex-1 overflow-y-auto py-2">
      <!-- Pipeline stages -->
      <div v-if="!agent.cacheHit">
        <p class="text-[10px] uppercase tracking-widest font-semibold text-text-muted mb-1 px-3">
          Pipeline
        </p>
        <TransitionGroup
          tag="div"
          enter-active-class="transition-all duration-300"
          enter-from-class="opacity-0 translate-x-2"
          enter-to-class="opacity-100 translate-x-0"
        >
          <StageRow
            v-for="stage in agent.stages"
            :key="stage.id"
            :stage="stage"
          />
        </TransitionGroup>
      </div>

      <!-- Retrieval details -->
      <RetrievalDetails
        v-if="agent.retrievalStats"
        :stats="agent.retrievalStats"
      />

      <!-- Fallbacks -->
      <div v-if="agent.fallbacks.length" class="px-3 mt-3">
        <p class="text-[10px] uppercase tracking-widest font-semibold text-text-muted mb-1.5">
          Fallbacks Activated
        </p>
        <ul class="space-y-1">
          <li
            v-for="(fb, i) in agent.fallbacks"
            :key="i"
            class="flex items-start gap-1.5 text-[11px] text-warning"
          >
            <Zap class="w-3 h-3 shrink-0 mt-0.5" aria-hidden="true" />
            {{ fb }}
          </li>
        </ul>
      </div>

      <!-- Reflection log -->
      <ReflectionLog
        v-if="agent.reflections.length"
        :reflections="agent.reflections"
      />
    </div>
  </div>
</template>
