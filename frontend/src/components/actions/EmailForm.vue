<script setup lang="ts">
import { ref } from 'vue'
import { Mail, Loader2 } from 'lucide-vue-next'
import { actionsApi } from '@/api/actions'
import { useUiStore } from '@/stores/ui'

const props = defineProps<{ open: boolean; sessionId?: string }>()
const emit = defineEmits<{ close: [] }>()

const ui = useUiStore()
const subject = ref('')
const body = ref('')
const isLoading = ref(false)
const step = ref<'form' | 'confirm'>('form')
const error = ref('')

function reset() {
  subject.value = ''
  body.value = ''
  step.value = 'form'
  error.value = ''
}

async function submit() {
  isLoading.value = true
  error.value = ''
  try {
    const { data } = await actionsApi.sendEmail({
      subject: subject.value,
      body: body.value,
      session_id: props.sessionId,
    })
    ui.addToast({ type: 'success', message: `Email sent · ref: ${data.reference_id ?? 'N/A'}` })
    reset()
    emit('close')
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Failed to send email.'
    step.value = 'form'
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition-all duration-200"
      enter-from-class="opacity-0"
      enter-to-class="opacity-100"
      leave-active-class="transition-all duration-150"
      leave-from-class="opacity-100"
      leave-to-class="opacity-0"
    >
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
        role="dialog"
        aria-modal="true"
        aria-labelledby="email-form-title"
        @click.self="emit('close')"
      >
        <div class="bg-bg-surface border border-bg-border rounded-2xl p-6 w-full max-w-md shadow-2xl animate-scale-in">
          <div class="flex items-center gap-3 mb-5">
            <div class="p-2 rounded-lg bg-domain-action/20 text-domain-action">
              <Mail class="w-4 h-4" aria-hidden="true" />
            </div>
            <h2 id="email-form-title" class="text-base font-semibold text-text-primary">
              Send Email to Supervisor
            </h2>
          </div>

          <template v-if="step === 'form'">
            <div class="space-y-4">
              <div>
                <label for="email-subject" class="block text-sm font-medium text-text-secondary mb-1.5">
                  Subject
                </label>
                <input
                  id="email-subject"
                  v-model="subject"
                  type="text"
                  class="input-field"
                  placeholder="e.g. Safety concern in Zone B"
                  :aria-describedby="error ? 'email-error' : undefined"
                />
              </div>
              <div>
                <label for="email-body" class="block text-sm font-medium text-text-secondary mb-1.5">
                  Message
                </label>
                <textarea
                  id="email-body"
                  v-model="body"
                  rows="4"
                  class="input-field resize-none"
                  placeholder="Describe your message…"
                  maxlength="400"
                />
                <p class="text-[11px] text-text-muted text-right mt-1">{{ body.length }}/400</p>
              </div>
              <p v-if="error" id="email-error" class="text-sm text-danger" role="alert">{{ error }}</p>
            </div>
            <div class="flex justify-end gap-3 mt-5">
              <button class="btn-ghost" @click="emit('close'); reset()">Cancel</button>
              <button
                class="btn-primary"
                :disabled="!subject.trim() || !body.trim()"
                @click="step = 'confirm'"
              >
                Review →
              </button>
            </div>
          </template>

          <template v-else>
            <div class="bg-bg-raised rounded-xl p-4 mb-5 space-y-2 text-sm">
              <p class="text-text-secondary"><span class="text-text-primary font-medium">To:</span> Your supervisor</p>
              <p class="text-text-secondary"><span class="text-text-primary font-medium">Subject:</span> {{ subject }}</p>
              <p class="text-text-secondary leading-relaxed"><span class="text-text-primary font-medium">Message:</span> {{ body }}</p>
            </div>
            <p class="text-sm text-text-secondary mb-5">
              You're about to send this email on your behalf. Proceed?
            </p>
            <div class="flex justify-end gap-3">
              <button class="btn-ghost" @click="step = 'form'">← Back</button>
              <button class="btn-primary" :disabled="isLoading" @click="submit">
                <Loader2 v-if="isLoading" class="w-4 h-4 animate-spin" aria-hidden="true" />
                Send Email
              </button>
            </div>
          </template>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
