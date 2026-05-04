import { useAuthStore } from '@/stores/auth'
import { useChatStore } from '@/stores/chat'
import { useAgentStore } from '@/stores/agent'
import { useUiStore } from '@/stores/ui'
import type { ChatMessage, Citation } from '@/types'

const MAX_RECONNECT_ATTEMPTS = 3
const RECONNECT_DELAYS = [1000, 2000, 4000]

export function useChat() {
  const auth = useAuthStore()
  const chatStore = useChatStore()
  const agentStore = useAgentStore()
  const ui = useUiStore()

  let tokenBuffer = ''
  let rafId: number | null = null
  let abortController: AbortController | null = null

  function flushTokenBuffer(sessionId: string, messageId: string) {
    if (tokenBuffer) {
      chatStore.appendToken(sessionId, messageId, tokenBuffer)
      tokenBuffer = ''
    }
    rafId = null
  }

  function scheduleFlush(sessionId: string, messageId: string) {
    if (rafId !== null) return
    rafId = requestAnimationFrame(() => flushTokenBuffer(sessionId, messageId))
  }

  async function sendMessage(
    query: string,
    sessionId?: string,
    attempt = 0,
  ): Promise<void> {
    abortController = new AbortController()
    const userMessageId = crypto.randomUUID()
    const assistantMessageId = crypto.randomUUID()

    const effectiveSessionId = sessionId ?? crypto.randomUUID()

    // Add user message immediately
    const userMsg: ChatMessage = {
      id: userMessageId,
      role: 'user',
      content: query,
      timestamp: new Date().toISOString(),
    }

    // Upsert session
    if (!chatStore.sessions.has(effectiveSessionId)) {
      chatStore.upsertSession({
        session_id: effectiveSessionId,
        title: query.slice(0, 40) + (query.length > 40 ? '…' : ''),
        created_at: new Date().toISOString(),
        last_message_at: new Date().toISOString(),
        turn_count: 0,
      })
    }

    chatStore.addMessage(effectiveSessionId, userMsg)
    chatStore.setActiveSession(effectiveSessionId)

    // Add streaming assistant placeholder
    const assistantMsg: ChatMessage = {
      id: assistantMessageId,
      role: 'assistant',
      content: '',
      timestamp: new Date().toISOString(),
      isStreaming: true,
    }
    chatStore.addMessage(effectiveSessionId, assistantMsg)
    chatStore.startStreaming(assistantMessageId)
    agentStore.start()
    ui.agentPanelOpen = true

    try {
      await streamSSE(
        query,
        effectiveSessionId,
        assistantMessageId,
        attempt,
      )
    } catch (err) {
      const isNetworkError = err instanceof Error &&
        (err.message.includes('network') || err.message.includes('Failed to fetch'))

      if (isNetworkError && attempt < MAX_RECONNECT_ATTEMPTS) {
        await new Promise(r => setTimeout(r, RECONNECT_DELAYS[attempt]))
        return sendMessage(query, effectiveSessionId, attempt + 1)
      }

      chatStore.setMessageError(
        effectiveSessionId,
        assistantMessageId,
        'Connection lost. Your question was saved — try again.',
      )
      chatStore.stopStreaming()
      agentStore.completeAll()
    }
  }

  async function streamSSE(
    query: string,
    sessionId: string,
    messageId: string,
    _attempt: number,
  ): Promise<void> {
    const token = auth.accessToken
    const body = JSON.stringify({ query, session_id: sessionId, stream: true })

    const response = await fetch('/api/v1/chat', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`,
        'Accept': 'text/event-stream',
      },
      body,
      signal: abortController?.signal,
    })

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }

    const reader = response.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    let citations: Citation[] = []
    let confidence: number | undefined
    let domain: string | undefined
    let cacheHit = false
    let finalSessionId = sessionId

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const raw = line.slice(6).trim()
        if (!raw || raw === '[DONE]') continue

        let event: Record<string, unknown>
        try {
          event = JSON.parse(raw)
        } catch {
          continue
        }

        const type = event.event as string

        if (type === 'session_id') {
          finalSessionId = event.session_id as string
          chatStore.setActiveSession(finalSessionId)
          chatStore.upsertSession({
            session_id: finalSessionId,
            title: query.slice(0, 40) + (query.length > 40 ? '…' : ''),
            created_at: new Date().toISOString(),
            last_message_at: new Date().toISOString(),
            turn_count: 0,
          })
        } else if (type === 'status') {
          agentStore.activateStage(event.stage as string)
        } else if (type === 'token') {
          tokenBuffer += event.content as string
          scheduleFlush(finalSessionId, messageId)
        } else if (type === 'metadata') {
          citations = (event.citations as Citation[]) ?? []
          confidence = event.confidence as number | undefined
          domain = event.domain as string | undefined
          cacheHit = Boolean(event.cache_hit)
          agentStore.setMetadata({
            citations,
            cache_hit: cacheHit,
            confidence,
            domain,
          })
        } else if (type === 'done') {
          // Flush any remaining tokens
          if (tokenBuffer) flushTokenBuffer(finalSessionId, messageId)
          if (rafId !== null) {
            cancelAnimationFrame(rafId)
            rafId = null
          }
          chatStore.finalizeMessage(finalSessionId, messageId, {
            citations,
            confidence,
            domain: domain as ChatMessage['domain'],
            cache_hit: cacheHit,
            isStreaming: false,
          })
          chatStore.stopStreaming()
          agentStore.completeAll()
          break
        } else if (type === 'error') {
          throw new Error(event.detail as string)
        }
      }
    }
  }

  function cancelStream() {
    abortController?.abort()
    chatStore.stopStreaming()
    agentStore.completeAll()
  }

  return { sendMessage, cancelStream }
}
