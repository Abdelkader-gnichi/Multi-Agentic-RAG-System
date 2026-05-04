import { useKbStore } from '@/stores/kb'
import { useUiStore } from '@/stores/ui'
import { kbApi } from '@/api/kb'
import { withRetry } from './useRetry'
import type { IngestionJobResponse } from '@/types'

export function useKnowledgeBase() {
  const kb = useKbStore()
  const ui = useUiStore()

  async function loadDocuments(department?: string) {
    kb.isLoading = true
    try {
      const { data } = await withRetry(() => kbApi.listDocuments({ department }))
      kb.setDocuments(data)
    } catch {
      ui.addToast({ type: 'error', message: 'Failed to load documents.' })
    } finally {
      kb.isLoading = false
    }
  }

  async function uploadDocument(
    file: File,
    opts?: { department?: string; title?: string },
  ): Promise<string | null> {
    try {
      const { data } = await kbApi.ingestDocument(file, opts)
      if (data.status === 'skipped') {
        return 'duplicate'
      }
      kb.upsertJob({
        job_id: data.job_id,
        document_id: null,
        status: 'queued',
        stage: null,
        total_chunks: null,
        processed_chunks: 0,
        error_message: null,
        created_at: new Date().toISOString(),
      })
      return data.job_id
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Upload failed'
      ui.addToast({ type: 'error', message: msg })
      return null
    }
  }

  function pollJob(jobId: string, onComplete?: (job: IngestionJobResponse) => void): () => void {
    const intervalId = setInterval(async () => {
      try {
        const { data } = await kbApi.getJobStatus(jobId)
        kb.upsertJob(data)
        if (data.status === 'completed') {
          clearInterval(intervalId)
          ui.addToast({ type: 'success', message: `Document ingested successfully.` })
          onComplete?.(data)
          await loadDocuments()
        } else if (data.status === 'failed') {
          clearInterval(intervalId)
          ui.addToast({ type: 'error', message: data.error_message ?? 'Ingestion failed.' })
        }
      } catch {
        // Ignore polling errors — continue polling
      }
    }, 3000)

    return () => clearInterval(intervalId)
  }

  async function deleteDocument(id: string): Promise<boolean> {
    try {
      await kbApi.deleteDocument(id)
      kb.removeDocument(id)
      ui.addToast({ type: 'success', message: 'Document deleted.' })
      return true
    } catch {
      ui.addToast({ type: 'error', message: 'Failed to delete document.' })
      return false
    }
  }

  return { loadDocuments, uploadDocument, pollJob, deleteDocument }
}
