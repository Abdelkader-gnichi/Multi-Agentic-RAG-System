<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { apiClient } from '@/api/client'
import type { HealthResponse } from '@/types'

const health = ref<HealthResponse | null>(null)
let intervalId: ReturnType<typeof setInterval> | null = null

const dotColor = {
  healthy:   'bg-success',
  degraded:  'bg-warning',
  unhealthy: 'bg-danger',
}

const dotLabel = {
  healthy:   'All systems operational',
  degraded:  'Degraded performance',
  unhealthy: 'System offline',
}

async function fetchHealth() {
  try {
    const { data } = await apiClient.get<HealthResponse>('/health')
    health.value = data
  } catch {
    health.value = { status: 'unhealthy', services: { postgres: 'error', elasticsearch: 'error', redis: 'error' }, timestamp: '' }
  }
}

onMounted(() => {
  fetchHealth()
  intervalId = setInterval(fetchHealth, 30_000)
})

onUnmounted(() => {
  if (intervalId) clearInterval(intervalId)
})
</script>

<template>
  <div class="group relative flex items-center gap-2">
    <span
      class="w-2 h-2 rounded-full shrink-0 transition-colors"
      :class="[
        health ? dotColor[health.status] : 'bg-text-muted',
        health?.status === 'unhealthy' ? 'animate-pulse' : '',
      ]"
      :aria-label="health ? dotLabel[health.status] : 'Checking system status'"
    />
    <span class="text-xs text-text-muted truncate">
      {{ health ? dotLabel[health.status] : 'Checking…' }}
    </span>

    <!-- Tooltip -->
    <div
      v-if="health"
      class="absolute bottom-6 left-0 hidden group-hover:flex flex-col gap-1.5 p-3 rounded-xl
             bg-bg-raised border border-bg-border shadow-xl text-xs w-48 z-50"
      role="tooltip"
    >
      <p class="font-medium text-text-primary mb-1">Service Status</p>
      <div
        v-for="[svc, status] in Object.entries(health.services)"
        :key="svc"
        class="flex items-center justify-between"
      >
        <span class="text-text-secondary capitalize">{{ svc }}</span>
        <span
          :class="status === 'ok' ? 'text-success' : 'text-danger'"
          class="font-medium"
        >
          {{ status === 'ok' ? 'OK' : 'Error' }}
        </span>
      </div>
    </div>
  </div>
</template>
