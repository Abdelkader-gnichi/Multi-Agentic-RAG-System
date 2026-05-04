import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { ChatSession, ChatMessage } from '@/types'

export const useChatStore = defineStore('chat', () => {
  const sessions = ref<Map<string, ChatSession>>(new Map())
  const messages = ref<Map<string, ChatMessage[]>>(new Map())
  const activeSessionId = ref<string | null>(null)
  const isStreaming = ref(false)
  const streamingMessageId = ref<string | null>(null)

  const sessionList = computed<ChatSession[]>(() => {
    return Array.from(sessions.value.values())
      .sort((a, b) => new Date(b.last_message_at).getTime() - new Date(a.last_message_at).getTime())
  })

  const activeMessages = computed<ChatMessage[]>(() => {
    if (!activeSessionId.value) return []
    return messages.value.get(activeSessionId.value) ?? []
  })

  const activeSession = computed<ChatSession | null>(() => {
    if (!activeSessionId.value) return null
    return sessions.value.get(activeSessionId.value) ?? null
  })

  function setActiveSession(sessionId: string) {
    activeSessionId.value = sessionId
  }

  function upsertSession(session: ChatSession) {
    sessions.value.set(session.session_id, session)
  }

  function removeSession(sessionId: string) {
    sessions.value.delete(sessionId)
    messages.value.delete(sessionId)
    if (activeSessionId.value === sessionId) {
      activeSessionId.value = null
    }
  }

  function addMessage(sessionId: string, message: ChatMessage) {
    const msgs = messages.value.get(sessionId) ?? []
    msgs.push(message)
    messages.value.set(sessionId, msgs)

    // Update session last_message_at
    const session = sessions.value.get(sessionId)
    if (session) {
      sessions.value.set(sessionId, {
        ...session,
        last_message_at: message.timestamp,
        turn_count: session.turn_count + 1,
      })
    }
  }

  function appendToken(sessionId: string, messageId: string, token: string) {
    const msgs = messages.value.get(sessionId)
    if (!msgs) return
    const msg = msgs.find(m => m.id === messageId)
    if (msg) msg.content += token
  }

  function finalizeMessage(
    sessionId: string,
    messageId: string,
    updates: Partial<ChatMessage>,
  ) {
    const msgs = messages.value.get(sessionId)
    if (!msgs) return
    const idx = msgs.findIndex(m => m.id === messageId)
    if (idx !== -1) {
      msgs[idx] = { ...msgs[idx], ...updates, isStreaming: false }
    }
  }

  function setMessageError(sessionId: string, messageId: string, error: string) {
    const msgs = messages.value.get(sessionId)
    if (!msgs) return
    const idx = msgs.findIndex(m => m.id === messageId)
    if (idx !== -1) {
      msgs[idx] = { ...msgs[idx], error, isStreaming: false }
    }
  }

  function startStreaming(messageId: string) {
    isStreaming.value = true
    streamingMessageId.value = messageId
  }

  function stopStreaming() {
    isStreaming.value = false
    streamingMessageId.value = null
  }

  function updateSessionTitle(sessionId: string, title: string) {
    const session = sessions.value.get(sessionId)
    if (session) sessions.value.set(sessionId, { ...session, title })
  }

  function setSessionMessages(sessionId: string, msgs: ChatMessage[]) {
    messages.value.set(sessionId, msgs)
  }

  return {
    sessions,
    messages,
    activeSessionId,
    isStreaming,
    streamingMessageId,
    sessionList,
    activeMessages,
    activeSession,
    setActiveSession,
    upsertSession,
    removeSession,
    addMessage,
    appendToken,
    finalizeMessage,
    setMessageError,
    startStreaming,
    stopStreaming,
    updateSessionTitle,
    setSessionMessages,
  }
})
