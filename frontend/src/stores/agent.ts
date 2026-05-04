import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { PipelineStage, Domain } from '@/types'

export interface ReflectionIteration {
  iteration: number
  maxIterations: number
  score: number
  feedback: string | null
  needsRetry: boolean
  safetyWeighted: boolean
}

export interface RetrievalStats {
  denseCount: number
  sparseCount: number
  fusedCount: number
  rerankedCount: number
  finalCount: number
}

const STAGE_DEFINITIONS: Array<{ id: string; label: string }> = [
  { id: 'cache_lookup',         label: 'Cache Lookup' },
  { id: 'intent_classification', label: 'Intent Classification' },
  { id: 'query_enhancement',    label: 'Query Enhancement' },
  { id: 'hybrid_retrieval',     label: 'Hybrid Retrieval' },
  { id: 'fusion',               label: 'Fusion (RRF)' },
  { id: 'reranking',            label: 'Re-ranking' },
  { id: 'context_optimization', label: 'Context Optimization' },
  { id: 'generation',           label: 'Generation' },
  { id: 'self_reflection',      label: 'Self-Reflection' },
  { id: 'citation_building',    label: 'Citation Building' },
  { id: 'action_execution',     label: 'Action Execution' },
]

// Map SSE stage strings to stage IDs
const STAGE_ALIAS: Record<string, string> = {
  retrieving:           'hybrid_retrieval',
  reranking:            'reranking',
  generating:           'generation',
  reflecting:           'self_reflection',
  fusing:               'fusion',
  enhancing:            'query_enhancement',
  classifying:          'intent_classification',
  optimizing:           'context_optimization',
  building_citations:   'citation_building',
  cache_lookup:         'cache_lookup',
  acting:               'action_execution',
  hybrid_retrieval:     'hybrid_retrieval',
  intent_classification: 'intent_classification',
  query_enhancement:    'query_enhancement',
  fusion:               'fusion',
  context_optimization: 'context_optimization',
  generation:           'generation',
  self_reflection:      'self_reflection',
  citation_building:    'citation_building',
}

export const useAgentStore = defineStore('agent', () => {
  const isActive = ref(false)
  const cacheHit = ref(false)
  const cacheSimilarity = ref<number | null>(null)
  const domain = ref<Domain | null>(null)
  const confidence = ref<number | null>(null)
  const isUrgent = ref(false)
  const stages = ref<PipelineStage[]>([])
  const reflections = ref<ReflectionIteration[]>([])
  const retrievalStats = ref<RetrievalStats | null>(null)
  const fallbacks = ref<string[]>([])
  const stageTimes = ref<Record<string, number>>({})

  function reset() {
    isActive.value = false
    cacheHit.value = false
    cacheSimilarity.value = null
    domain.value = null
    confidence.value = null
    isUrgent.value = false
    reflections.value = []
    retrievalStats.value = null
    fallbacks.value = []
    stageTimes.value = {}
    stages.value = STAGE_DEFINITIONS.map(s => ({
      id: s.id,
      label: s.label,
      status: 'pending' as const,
    }))
  }

  function start() {
    reset()
    isActive.value = true
  }

  function activateStage(sseStage: string) {
    const stageId = STAGE_ALIAS[sseStage] ?? sseStage
    const idx = stages.value.findIndex(s => s.id === stageId)
    if (idx === -1) return

    // Complete all previous pending stages
    for (let i = 0; i < idx; i++) {
      if (stages.value[i].status === 'pending') {
        stages.value[i] = { ...stages.value[i], status: 'completed' }
      }
    }
    stages.value[idx] = { ...stages.value[idx], status: 'active' }
    stageTimes.value[stageId] = Date.now()
  }

  function completeStage(stageId: string) {
    const idx = stages.value.findIndex(s => s.id === stageId)
    if (idx === -1) return
    const elapsed = stageTimes.value[stageId]
      ? Date.now() - stageTimes.value[stageId]
      : undefined
    stages.value[idx] = { ...stages.value[idx], status: 'completed', latencyMs: elapsed }
  }

  function completeAll() {
    stages.value = stages.value.map(s => ({
      ...s,
      status: s.status === 'pending' || s.status === 'active' ? 'completed' : s.status,
    }))
    isActive.value = false
  }

  function setCacheHit(similarity?: number) {
    cacheHit.value = true
    cacheSimilarity.value = similarity ?? null
    stages.value = stages.value.map(s => ({ ...s, status: 'completed' as const }))
    isActive.value = false
  }

  function setMetadata(data: { citations?: unknown; cache_hit?: boolean; confidence?: number; domain?: string }) {
    if (data.confidence != null) confidence.value = data.confidence
    if (data.domain) domain.value = data.domain as Domain
    if (data.cache_hit) setCacheHit()
  }

  function addReflection(iter: ReflectionIteration) {
    reflections.value.push(iter)
  }

  function addFallback(message: string) {
    fallbacks.value.push(message)
  }

  return {
    isActive,
    cacheHit,
    cacheSimilarity,
    domain,
    confidence,
    isUrgent,
    stages,
    reflections,
    retrievalStats,
    fallbacks,
    reset,
    start,
    activateStage,
    completeStage,
    completeAll,
    setCacheHit,
    setMetadata,
    addReflection,
    addFallback,
  }
})
