<script setup lang="ts">
import { ref } from 'vue'
import { Wrench, Loader2 } from 'lucide-vue-next'
import { actionsApi } from '@/api/actions'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ open: boolean; sessionId?: string }>()
const emit = defineEmits<{ close: [] }>()

const ui = useUiStore()
const machineId = ref('')
const description = ref('')
const severity = ref<'low' | 'medium' | 'high' | 'critical'>('medium')
const location = ref('')
const isLoading = ref(false)
const step = ref<'form' | 'confirm'>('form')
const error = ref('')

const severities = [
  { value: 'low',      label: 'Low',      color: 'text-success' },
  { value: 'medium',   label: 'Medium',   color: 'text-warning' },
  { value: 'high',     label: 'High',     color: 'text-domain-maintenance' },
  { value: 'critical', label: 'Critical', color: 'text-danger' },
] as const

function reset() {
  machineId.value = ''
  description.value = ''
  severity.value = 'medium'
  location.value = ''
  step.value = 'form'
  error.value = ''
}

async function submit() {
  isLoading.value = true
  error.value = ''
  try {
    const { data } = await actionsApi.reportFailure({
      machine_id: machineId.value,
      failure_description: description.value,
      severity: severity.value,
      location: location.value,
      session_id: props.sessionId,
    })
    ui.addToast({ type: 'success', message: `Failure reported · ref: ${data.reference_id ?? 'N/A'}` })
    reset()
    emit('close')
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Failed to submit report.'
    step.value = 'form'
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0" enter-to-class="opacity-100">
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
        role="dialog" aria-modal="true" aria-labelledby="failure-form-title"
        @click.self="emit('close')"
      >
        <div class="bg-bg-surface border border-bg-border rounded-2xl p-6 w-full max-w-md shadow-2xl animate-scale-in">
          <div class="flex items-center gap-3 mb-5">
            <div class="p-2 rounded-lg bg-domain-maintenance/20 text-domain-maintenance">
              <Wrench class="w-4 h-4" aria-hidden="true" />
            </div>
            <h2 id="failure-form-title" class="text-base font-semibold text-text-primary">Report Machine Failure</h2>
          </div>

          <template v-if="step === 'form'">
            <div class="space-y-4">
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label for="machine-id" class="block text-sm font-medium text-text-secondary mb-1.5">Machine ID</label>
                  <input id="machine-id" v-model="machineId" type="text" class="input-field" placeholder="e.g. M4, CNC-01" />
                </div>
                <div>
                  <label for="location" class="block text-sm font-medium text-text-secondary mb-1.5">Location</label>
                  <input id="location" v-model="location" type="text" class="input-field" placeholder="e.g. Zone B, Floor 2" />
                </div>
              </div>
              <div>
                <label class="block text-sm font-medium text-text-secondary mb-2">Severity</label>
                <div class="grid grid-cols-4 gap-2">
                  <label
                    v-for="s in severities"
                    :key="s.value"
                    class="flex flex-col items-center gap-1 p-2 rounded-lg border cursor-pointer transition-all text-xs font-medium"
                    :class="severity === s.value
                      ? 'border-accent bg-accent/10 ' + s.color
                      : 'border-bg-border hover:border-bg-raised ' + s.color"
                  >
                    <input v-model="severity" type="radio" :value="s.value" class="sr-only" />
                    {{ s.label }}
                  </label>
                </div>
              </div>
              <div>
                <label for="failure-desc" class="block text-sm font-medium text-text-secondary mb-1.5">Description</label>
                <textarea id="failure-desc" v-model="description" rows="3" class="input-field resize-none" placeholder="Describe the failure in detail…" />
              </div>
              <p v-if="error" class="text-sm text-danger" role="alert">{{ error }}</p>
            </div>
            <div class="flex justify-end gap-3 mt-5">
              <button class="btn-ghost" @click="emit('close'); reset()">Cancel</button>
              <button class="btn-primary" :disabled="!machineId.trim() || !description.trim() || !location.trim()" @click="step = 'confirm'">Review →</button>
            </div>
          </template>

          <template v-else>
            <div class="bg-bg-raised rounded-xl p-4 mb-5 space-y-2 text-sm">
              <p class="text-text-secondary"><span class="text-text-primary font-medium">Machine:</span> {{ machineId }} · {{ location }}</p>
              <p class="text-text-secondary"><span class="text-text-primary font-medium">Severity:</span>
                <span :class="severities.find(s => s.value === severity)?.color"> {{ severity.toUpperCase() }}</span>
              </p>
              <p class="text-text-secondary"><span class="text-text-primary font-medium">Description:</span> {{ description }}</p>
            </div>
            <p class="text-sm text-text-secondary mb-5">
              You're about to report <strong class="text-text-primary">{{ machineId }}</strong> as a
              <span :class="severities.find(s => s.value === severity)?.color + ' font-semibold'"> {{ severity }}</span>
              severity failure. The maintenance team will be notified immediately.
            </p>
            <div class="flex justify-end gap-3">
              <button class="btn-ghost" @click="step = 'form'">← Back</button>
              <button class="btn-primary" :disabled="isLoading" @click="submit">
                <Loader2 v-if="isLoading" class="w-4 h-4 animate-spin" aria-hidden="true" />
                Submit Report
              </button>
            </div>
          </template>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
