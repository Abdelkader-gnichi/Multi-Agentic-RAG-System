<script setup lang="ts">
import { ref } from 'vue'
import { Users, Loader2 } from 'lucide-vue-next'
import { actionsApi } from '@/api/actions'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ open: boolean; sessionId?: string }>()
const emit = defineEmits<{ close: [] }>()

const ui = useUiStore()
const withRole = ref<'hr' | 'supervisor' | 'manager' | 'team_lead'>('hr')
const preferredDate = ref('')
const preferredTime = ref('')
const topic = ref('')
const isLoading = ref(false)
const step = ref<'form' | 'confirm'>('form')
const error = ref('')

const roles = [
  { value: 'hr',         label: 'HR' },
  { value: 'supervisor', label: 'Supervisor' },
  { value: 'manager',    label: 'Manager' },
  { value: 'team_lead',  label: 'Team Lead' },
] as const

function reset() {
  withRole.value = 'hr'
  preferredDate.value = ''
  preferredTime.value = ''
  topic.value = ''
  step.value = 'form'
  error.value = ''
}

async function submit() {
  isLoading.value = true
  error.value = ''
  try {
    const dt = `${preferredDate.value}T${preferredTime.value || '09:00'}:00`
    const { data } = await actionsApi.scheduleMeeting({
      with_role: withRole.value,
      preferred_datetime: dt,
      topic: topic.value,
      session_id: props.sessionId,
    })
    ui.addToast({ type: 'success', message: `Meeting scheduled · ref: ${data.reference_id ?? 'N/A'}` })
    reset()
    emit('close')
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Failed to schedule meeting.'
    step.value = 'form'
  } finally {
    isLoading.value = false
  }
}

const today = new Date().toISOString().split('T')[0]
</script>

<template>
  <Teleport to="body">
    <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0" enter-to-class="opacity-100">
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
        role="dialog" aria-modal="true" aria-labelledby="meeting-form-title"
        @click.self="emit('close')"
      >
        <div class="bg-bg-surface border border-bg-border rounded-2xl p-6 w-full max-w-md shadow-2xl animate-scale-in">
          <div class="flex items-center gap-3 mb-5">
            <div class="p-2 rounded-lg bg-domain-onboarding/20 text-domain-onboarding">
              <Users class="w-4 h-4" aria-hidden="true" />
            </div>
            <h2 id="meeting-form-title" class="text-base font-semibold text-text-primary">Schedule Meeting</h2>
          </div>

          <template v-if="step === 'form'">
            <div class="space-y-4">
              <div>
                <label for="meet-with" class="block text-sm font-medium text-text-secondary mb-1.5">Meet with</label>
                <select id="meet-with" v-model="withRole" class="input-field">
                  <option v-for="r in roles" :key="r.value" :value="r.value">{{ r.label }}</option>
                </select>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label for="meet-date" class="block text-sm font-medium text-text-secondary mb-1.5">Date</label>
                  <input id="meet-date" v-model="preferredDate" type="date" class="input-field" :min="today" />
                </div>
                <div>
                  <label for="meet-time" class="block text-sm font-medium text-text-secondary mb-1.5">Time</label>
                  <input id="meet-time" v-model="preferredTime" type="time" class="input-field" />
                </div>
              </div>
              <div>
                <label for="meet-topic" class="block text-sm font-medium text-text-secondary mb-1.5">Topic</label>
                <input id="meet-topic" v-model="topic" type="text" class="input-field" placeholder="e.g. Performance review, onboarding follow-up" />
              </div>
              <p v-if="error" class="text-sm text-danger" role="alert">{{ error }}</p>
            </div>
            <div class="flex justify-end gap-3 mt-5">
              <button class="btn-ghost" @click="emit('close'); reset()">Cancel</button>
              <button class="btn-primary" :disabled="!preferredDate || !topic.trim()" @click="step = 'confirm'">Review →</button>
            </div>
          </template>

          <template v-else>
            <div class="bg-bg-raised rounded-xl p-4 mb-5 space-y-2 text-sm">
              <p class="text-text-secondary"><span class="text-text-primary font-medium">With:</span> {{ roles.find(r => r.value === withRole)?.label }}</p>
              <p class="text-text-secondary"><span class="text-text-primary font-medium">When:</span> {{ preferredDate }} {{ preferredTime }}</p>
              <p class="text-text-secondary"><span class="text-text-primary font-medium">Topic:</span> {{ topic }}</p>
            </div>
            <p class="text-sm text-text-secondary mb-5">Schedule this meeting on your behalf?</p>
            <div class="flex justify-end gap-3">
              <button class="btn-ghost" @click="step = 'form'">← Back</button>
              <button class="btn-primary" :disabled="isLoading" @click="submit">
                <Loader2 v-if="isLoading" class="w-4 h-4 animate-spin" aria-hidden="true" />
                Schedule Meeting
              </button>
            </div>
          </template>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
