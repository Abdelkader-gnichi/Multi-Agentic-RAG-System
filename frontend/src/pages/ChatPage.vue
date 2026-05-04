<script setup lang="ts">
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  Send, Square, MessageSquare, Hexagon,
  Mail, Calendar, Users, Wrench, ChevronDown,
} from 'lucide-vue-next'
import { useTextareaAutosize } from '@vueuse/core'
import { useChatStore } from '@/stores/chat'
import { useAgentStore } from '@/stores/agent'
import { useUiStore } from '@/stores/ui'
import { useChat } from '@/composables/useChat'
import { chatApi } from '@/api/chat'
import ThreeColumnLayout from '@/components/layout/ThreeColumnLayout.vue'
import ChatMessage from '@/components/chat/ChatMessage.vue'
import PipelinePanel from '@/components/agent/PipelinePanel.vue'
import EmailForm from '@/components/actions/EmailForm.vue'
import LeaveForm from '@/components/actions/LeaveForm.vue'
import MeetingForm from '@/components/actions/MeetingForm.vue'
import FailureReportForm from '@/components/actions/FailureReportForm.vue'

const route = useRoute()
const chatStore = useChatStore()
const agentStore = useAgentStore()
const ui = useUiStore()
const { sendMessage, cancelStream } = useChat()

const messagesEl = ref<HTMLElement | null>(null)
const showQuickActions = ref(false)
const activeForm = ref<'email' | 'leave' | 'meeting' | 'failure' | null>(null)

const query = ref('')
const { textarea } = useTextareaAutosize({ input: query })

const isStreaming = computed(() => chatStore.isStreaming)
const messages = computed(() => chatStore.activeMessages)
const canSend = computed(() => query.value.trim().length > 0 && !isStreaming.value)

const quickActions = [
  { key: 'email',   label: 'Send email to supervisor', icon: Mail },
  { key: 'leave',   label: 'Book leave',               icon: Calendar },
  { key: 'meeting', label: 'Schedule meeting',          icon: Users },
  { key: 'failure', label: 'Report machine failure',    icon: Wrench },
] as const

// Load session from URL param
onMounted(async () => {
  const sid = route.params.sessionId as string | undefined
  if (sid && sid !== chatStore.activeSessionId) {
    chatStore.setActiveSession(sid)
    if (!chatStore.messages.has(sid)) {
      try {
        const { data } = await chatApi.getConversation(sid)
        const mapped = data.turns.map(t => ({
          id: crypto.randomUUID(),
          role: t.role as 'user' | 'assistant',
          content: t.content,
          timestamp: t.timestamp,
          citations: (t.metadata?.citations as import('@/types').Citation[]) ?? [],
        }))
        chatStore.setSessionMessages(sid, mapped)
        chatStore.upsertSession({
          session_id: sid,
          title: mapped[0]?.content.slice(0, 40) ?? 'Conversation',
          created_at: mapped[0]?.timestamp ?? new Date().toISOString(),
          last_message_at: mapped[mapped.length - 1]?.timestamp ?? new Date().toISOString(),
          turn_count: data.turn_count,
        })
      } catch {
        // New session
      }
    }
  }
})

async function scrollToBottom() {
  await nextTick()
  if (messagesEl.value) {
    messagesEl.value.scrollTo({ top: messagesEl.value.scrollHeight, behavior: 'smooth' })
  }
}

watch(() => messages.value.length, scrollToBottom)
watch(() => chatStore.isStreaming, (v) => { if (v) scrollToBottom() })

async function handleSend() {
  const q = query.value.trim()
  if (!q || isStreaming.value) return
  query.value = ''
  const sid = route.params.sessionId as string | undefined
  await sendMessage(q, sid)
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}

function openQuickAction(key: typeof quickActions[number]['key']) {
  activeForm.value = key
  showQuickActions.value = false
}
</script>

<template>
  <ThreeColumnLayout>
    <template #default>
      <div class="flex flex-col h-full">
        <!-- Messages area -->
        <div
          ref="messagesEl"
          class="flex-1 overflow-y-auto px-4 md:px-6 lg:px-8 py-4"
          aria-live="polite"
          aria-label="Conversation messages"
        >
          <!-- Empty state -->
          <div
            v-if="messages.length === 0"
            class="flex flex-col items-center justify-center h-full text-center max-w-md mx-auto"
          >
            <div class="p-4 rounded-2xl bg-accent/10 ring-1 ring-accent/20 mb-4">
              <Hexagon class="w-10 h-10 text-accent" aria-hidden="true" />
            </div>
            <h2 class="text-lg font-semibold text-text-primary mb-2">
              How can I help you today?
            </h2>
            <p class="text-sm text-text-secondary mb-6 leading-relaxed">
              Ask about HR policies, safety procedures, maintenance issues, or onboarding steps.
              I can also take actions on your behalf.
            </p>
            <div class="grid grid-cols-2 gap-2 w-full text-left">
              <button
                v-for="action in quickActions"
                :key="action.key"
                class="flex items-center gap-2 p-3 rounded-xl bg-bg-raised border border-bg-border
                       hover:border-accent/50 hover:bg-accent/5 transition-all text-sm text-text-secondary
                       hover:text-text-primary"
                @click="openQuickAction(action.key)"
              >
                <component :is="action.icon" class="w-4 h-4 text-accent shrink-0" aria-hidden="true" />
                {{ action.label }}
              </button>
            </div>
          </div>

          <!-- Message list -->
          <div v-else class="max-w-3xl mx-auto space-y-2">
            <ChatMessage
              v-for="msg in messages"
              :key="msg.id"
              :message="msg"
              @regenerate="sendMessage(messages.find(m => m.role === 'user' && messages.indexOf(m) < messages.indexOf(msg))?.content ?? '', chatStore.activeSessionId ?? undefined)"
              @copy="ui.addToast({ type: 'success', message: 'Copied to clipboard' })"
            />
          </div>
        </div>

        <!-- Scroll to bottom -->
        <div
          v-if="messages.length > 0"
          class="flex justify-center py-1 shrink-0"
        >
          <button
            class="btn-ghost text-xs gap-1 py-1"
            aria-label="Scroll to bottom"
            @click="scrollToBottom"
          >
            <ChevronDown class="w-3 h-3" aria-hidden="true" />
          </button>
        </div>

        <!-- Input area -->
        <div class="shrink-0 border-t border-bg-border bg-bg-surface/80 backdrop-blur-sm px-4 py-3">
          <div class="max-w-3xl mx-auto">
            <div class="relative flex items-end gap-2 bg-bg-raised border border-bg-border
                        rounded-xl transition-colors focus-within:border-accent/60">
              <textarea
                ref="textarea"
                v-model="query"
                class="flex-1 bg-transparent resize-none px-4 pt-3 pb-3 text-sm text-text-primary
                       placeholder:text-text-muted focus:outline-none max-h-36 leading-relaxed"
                placeholder="Ask anything about safety, HR, maintenance…"
                :rows="1"
                :maxlength="4000"
                :disabled="isStreaming"
                aria-label="Message input"
                aria-multiline="true"
                @keydown="handleKeydown"
              />
              <div class="flex items-center gap-1 pr-2 pb-2 shrink-0">
                <!-- Quick actions -->
                <div class="relative">
                  <button
                    class="btn-ghost p-2"
                    aria-label="Quick actions"
                    :aria-expanded="showQuickActions"
                    @click="showQuickActions = !showQuickActions"
                  >
                    <Hexagon class="w-4 h-4 text-accent" aria-hidden="true" />
                  </button>
                  <Transition
                    enter-active-class="transition-all duration-150"
                    enter-from-class="opacity-0 translate-y-1 scale-95"
                    enter-to-class="opacity-100 translate-y-0 scale-100"
                    leave-active-class="transition-all duration-100"
                    leave-from-class="opacity-100 translate-y-0 scale-100"
                    leave-to-class="opacity-0 translate-y-1 scale-95"
                  >
                    <div
                      v-if="showQuickActions"
                      class="absolute bottom-10 right-0 bg-bg-surface border border-bg-border
                             rounded-xl shadow-xl p-1 w-52 z-10"
                    >
                      <button
                        v-for="action in quickActions"
                        :key="action.key"
                        class="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm
                               text-text-secondary hover:text-text-primary hover:bg-bg-raised
                               transition-colors text-left"
                        @click="openQuickAction(action.key)"
                      >
                        <component :is="action.icon" class="w-3.5 h-3.5 text-accent shrink-0" aria-hidden="true" />
                        {{ action.label }}
                      </button>
                    </div>
                  </Transition>
                </div>

                <!-- Send / Cancel -->
                <button
                  v-if="!isStreaming"
                  class="btn-primary p-2 rounded-lg"
                  :disabled="!canSend"
                  aria-label="Send message"
                  @click="handleSend"
                >
                  <Send class="w-4 h-4" aria-hidden="true" />
                </button>
                <button
                  v-else
                  class="btn-ghost p-2 rounded-lg text-danger hover:text-danger/80"
                  aria-label="Cancel generation"
                  @click="cancelStream"
                >
                  <Square class="w-4 h-4" aria-hidden="true" />
                </button>
              </div>
            </div>

            <!-- Char counter -->
            <p
              v-if="query.length > 3500"
              class="text-[11px] text-warning text-right mt-1"
              aria-live="polite"
            >
              {{ query.length }}/4000
            </p>
            <p class="text-[10px] text-text-muted text-center mt-1">
              Enter to send · Shift+Enter for new line
            </p>
          </div>
        </div>
      </div>
    </template>

    <template #agent-panel>
      <PipelinePanel v-if="agentStore.isActive || agentStore.stages.some(s => s.status !== 'pending')" />
      <div
        v-else
        class="flex flex-col items-center justify-center h-full text-center p-6"
        aria-label="Agent panel idle"
      >
        <MessageSquare class="w-8 h-8 text-text-muted mb-2" aria-hidden="true" />
        <p class="text-xs text-text-muted">Agent activity will appear here during a query</p>
      </div>
    </template>
  </ThreeColumnLayout>

  <!-- Action modals -->
  <EmailForm
    :open="activeForm === 'email'"
    :session-id="chatStore.activeSessionId ?? undefined"
    @close="activeForm = null"
  />
  <LeaveForm
    :open="activeForm === 'leave'"
    :session-id="chatStore.activeSessionId ?? undefined"
    @close="activeForm = null"
  />
  <MeetingForm
    :open="activeForm === 'meeting'"
    :session-id="chatStore.activeSessionId ?? undefined"
    @close="activeForm = null"
  />
  <FailureReportForm
    :open="activeForm === 'failure'"
    :session-id="chatStore.activeSessionId ?? undefined"
    @close="activeForm = null"
  />
</template>
