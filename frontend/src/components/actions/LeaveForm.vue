<script setup lang="ts">
import { ref, computed } from 'vue'
import { Calendar, Loader2 } from 'lucide-vue-next'
import { actionsApi } from '@/api/actions'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ open: boolean; sessionId?: string }>()
const emit = defineEmits<{ close: [] }>()

const ui = useUiStore()
const startDate = ref('')
const endDate = ref('')
const reason = ref('')
const isLoading = ref(false)
const step = ref<'form' | 'confirm'>('form')
const error = ref('')

const duration = computed(() => {
  if (!startDate.value || !endDate.value) return null
  const diff = new Date(endDate.value).getTime() - new Date(startDate.value).getTime()
  const days = Math.ceil(diff / 86400000) + 1
  return days > 0 ? days : null
})

function reset() {
  startDate.value = ''
  endDate.value = ''
  reason.value = ''
  step.value = 'form'
  error.value = ''
}

async function submit() {
  isLoading.value = true
  error.value = ''
  try {
    const { data } = await actionsApi.bookLeave({
      start_date: startDate.value,
      end_date: endDate.value,
      reason: reason.value,
      session_id: props.sessionId,
    })
    ui.addToast({ type: 'success', message: `Leave request submitted · ref: ${data.reference_id ?? 'N/A'}` })
    reset()
    emit('close')
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Failed to submit leave request.'
    step.value = 'form'
  } finally {
    isLoading.value = false
  }
}

const today = new Date().toISOString().split('T')[0]
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition-all duration-200"
      enter-from-class="opacity-0"
      enter-to-class="opacity-100"
    >
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
        role="dialog"
        aria-modal="true"
        aria-labelledby="leave-form-title"
        @click.self="emit('close')"
      >
        <div class="bg-bg-surface border border-bg-border rounded-2xl p-6 w-full max-w-md shadow-2xl animate-scale-in">
          <div class="flex items-center gap-3 mb-5">
            <div class="p-2 rounded-lg bg-domain-hr/20 text-domain-hr">
              <Calendar class="w-4 h-4" aria-hidden="true" />
            </div>
            <h2 id="leave-form-title" class="text-base font-semibold text-text-primary">Book Leave</h2>
          </div>

          <template v-if="step === 'form'">
            <div class="space-y-4">
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label for="start-date" class="block text-sm font-medium text-text-secondary mb-1.5">Start date</label>
                  <input id="start-date" v-model="startDate" type="date" class="input-field" :min="today" />
                </div>
                <div>
                  <label for="end-date" class="block text-sm font-medium text-text-secondary mb-1.5">End date</label>
                  <input id="end-date" v-model="endDate" type="date" class="input-field" :min="startDate || today" />
                </div>
              </div>
              <p v-if="duration" class="text-xs text-text-secondary">Duration: <span class="text-accent font-medium">{{ duration }} day{{ duration > 1 ? 's' : '' }}</span></p>
              <div>
                <label for="leave-reason" class="block text-sm font-medium text-text-secondary mb-1.5">Reason</label>
                <input id="leave-reason" v-model="reason" type="text" class="input-field" placeholder="e.g. Personal leave, medical appointment" />
              </div>
              <p v-if="error" class="text-sm text-danger" role="alert">{{ error }}</p>
            </div>
            <div class="flex justify-end gap-3 mt-5">
              <button class="btn-ghost" @click="emit('close'); reset()">Cancel</button>
              <button class="btn-primary" :disabled="!startDate || !endDate || !reason.trim()" @click="step = 'confirm'">
                Review →
              </button>
            </div>
          </template>

          <template v-else>
            <div class="bg-bg-raised rounded-xl p-4 mb-5 space-y-2 text-sm">
              <p class="text-text-secondary"><span class="text-text-primary font-medium">Period:</span> {{ startDate }} → {{ endDate }} ({{ duration }} days)</p>
              <p class="text-text-secondary"><span class="text-text-primary font-medium">Reason:</span> {{ reason }}</p>
            </div>
            <p class="text-sm text-text-secondary mb-5">Submit this leave request on your behalf?</p>
            <div class="flex justify-end gap-3">
              <button class="btn-ghost" @click="step = 'form'">← Back</button>
              <button class="btn-primary" :disabled="isLoading" @click="submit">
                <Loader2 v-if="isLoading" class="w-4 h-4 animate-spin" aria-hidden="true" />
                Submit Request
              </button>
            </div>
          </template>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
