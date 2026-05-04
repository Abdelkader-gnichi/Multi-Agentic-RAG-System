import { apiClient } from './client'
import type { ConversationResponse, QueryResponse, QueryRequest } from '@/types'

export const chatApi = {
  sendBlocking(data: QueryRequest) {
    return apiClient.post<QueryResponse>('/chat', { ...data, stream: false })
  },

  getConversation(sessionId: string) {
    return apiClient.get<ConversationResponse>(`/chat/conversations/${sessionId}`)
  },

  deleteConversation(sessionId: string) {
    return apiClient.delete(`/chat/conversations/${sessionId}`)
  },

  // Returns the raw URL for EventSource (SSE)
  getStreamUrl(): string {
    return '/api/v1/chat'
  },
}
