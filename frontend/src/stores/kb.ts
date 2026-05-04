import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { DocumentResponse, IngestionJobResponse } from '@/types'

export const useKbStore = defineStore('kb', () => {
  const documents = ref<DocumentResponse[]>([])
  const isLoading = ref(false)
  const activeJobs = ref<Map<string, IngestionJobResponse>>(new Map())
  const departmentFilter = ref<string | null>(null)
  const fileTypeFilter = ref<string | null>(null)
  const statusFilter = ref<'active' | 'inactive' | null>(null)

  function setDocuments(docs: DocumentResponse[]) {
    documents.value = docs
  }

  function removeDocument(id: string) {
    documents.value = documents.value.filter(d => d.id !== id)
  }

  function upsertJob(job: IngestionJobResponse) {
    activeJobs.value.set(job.job_id, job)
  }

  function removeJob(jobId: string) {
    activeJobs.value.delete(jobId)
  }

  function onDocumentIngested(doc: DocumentResponse) {
    const idx = documents.value.findIndex(d => d.id === doc.id)
    if (idx !== -1) documents.value[idx] = doc
    else documents.value.unshift(doc)
  }

  return {
    documents,
    isLoading,
    activeJobs,
    departmentFilter,
    fileTypeFilter,
    statusFilter,
    setDocuments,
    removeDocument,
    upsertJob,
    removeJob,
    onDocumentIngested,
  }
})
