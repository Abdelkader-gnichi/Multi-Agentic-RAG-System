import { apiClient } from './client'
import type { DocumentResponse, IngestionJobResponse, IngestResponse } from '@/types'

export const kbApi = {
  listDocuments(params?: { department?: string; page?: number; limit?: number }) {
    return apiClient.get<DocumentResponse[]>('/kb/documents', { params })
  },

  ingestDocument(file: File, opts?: { department?: string; title?: string }) {
    const form = new FormData()
    form.append('file', file)
    if (opts?.department) form.append('department', opts.department)
    if (opts?.title) form.append('title', opts.title)
    return apiClient.post<IngestResponse>('/kb/ingest', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  getJobStatus(jobId: string) {
    return apiClient.get<IngestionJobResponse>(`/kb/status/${jobId}`)
  },

  deleteDocument(documentId: string) {
    return apiClient.delete(`/kb/documents/${documentId}`)
  },
}
