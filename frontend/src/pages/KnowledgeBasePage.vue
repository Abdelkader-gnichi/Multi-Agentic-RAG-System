<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { BookOpen, Plus, X } from 'lucide-vue-next'
import { useKbStore } from '@/stores/kb'
import { useKnowledgeBase } from '@/composables/useKnowledgeBase'
import ThreeColumnLayout from '@/components/layout/ThreeColumnLayout.vue'
import DocumentCard from '@/components/kb/DocumentCard.vue'
import UploadZone from '@/components/kb/UploadZone.vue'
import IngestionProgress from '@/components/kb/IngestionProgress.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import type { DocumentResponse, IngestionJobResponse } from '@/types'

const kb = useKbStore()
const { loadDocuments, uploadDocument, pollJob, deleteDocument } = useKnowledgeBase()

// Upload modal
const uploadOpen = ref(false)
const selectedFile = ref<File | null>(null)
const department = ref('')
const title = ref('')
const activeJob = ref<IngestionJobResponse | null>(null)
const stopPolling = ref<(() => void) | null>(null)
const isDuplicate = ref(false)

// Delete dialog
const deleteTarget = ref<DocumentResponse | null>(null)

onMounted(() => loadDocuments())

const filteredDocs = computed(() => {
  return kb.documents.filter(d => {
    if (kb.departmentFilter && d.department !== kb.departmentFilter) return false
    if (kb.fileTypeFilter && d.file_type !== kb.fileTypeFilter) return false
    if (kb.statusFilter === 'active' && !d.is_active) return false
    if (kb.statusFilter === 'inactive' && d.is_active) return false
    return true
  })
})

const departments = computed(() => {
  const depts = new Set(kb.documents.map(d => d.department).filter(Boolean))
  return Array.from(depts) as string[]
})

function onFileSelected(file: File) {
  selectedFile.value = file
}

async function handleUpload() {
  if (!selectedFile.value) return
  isDuplicate.value = false
  const result = await uploadDocument(selectedFile.value, {
    department: department.value || undefined,
    title: title.value || undefined,
  })
  if (result === 'duplicate') {
    isDuplicate.value = true
    return
  }
  if (result) {
    // Start polling
    const stop = pollJob(result, (job) => {
      activeJob.value = job
    })
    stopPolling.value = stop
    // Trigger poll immediately by getting initial status
    activeJob.value = {
      job_id: result,
      document_id: null,
      status: 'queued',
      stage: null,
      total_chunks: null,
      processed_chunks: 0,
      error_message: null,
      created_at: new Date().toISOString(),
    }
  }
}

function closeUpload() {
  stopPolling.value?.()
  stopPolling.value = null
  activeJob.value = null
  selectedFile.value = null
  department.value = ''
  title.value = ''
  isDuplicate.value = false
  uploadOpen.value = false
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  await deleteDocument(deleteTarget.value.id)
  deleteTarget.value = null
}
</script>

<template>
  <ThreeColumnLayout>
    <template #default>
      <div class="flex-1 overflow-y-auto">
        <div class="max-w-5xl mx-auto px-4 md:px-6 py-6">
          <!-- Header -->
          <div class="flex items-center justify-between mb-6">
            <div>
              <h1 class="text-xl font-semibold text-text-primary flex items-center gap-2">
                <BookOpen class="w-5 h-5 text-accent" aria-hidden="true" /> Knowledge Base
              </h1>
              <p class="text-sm text-text-secondary mt-0.5">Manage the documents powering the RAG system</p>
            </div>
            <button class="btn-primary" @click="uploadOpen = true">
              <Plus class="w-4 h-4" aria-hidden="true" /> Upload Document
            </button>
          </div>

          <div class="flex gap-4">
            <!-- Filters sidebar -->
            <aside class="w-44 shrink-0 space-y-4" aria-label="Document filters">
              <div>
                <p class="text-[11px] uppercase tracking-widest font-semibold text-text-muted mb-2">Department</p>
                <div class="space-y-1">
                  <button
                    class="w-full text-left text-xs px-2 py-1 rounded-lg transition-colors"
                    :class="!kb.departmentFilter ? 'text-accent bg-accent/10' : 'text-text-secondary hover:bg-bg-raised'"
                    @click="kb.departmentFilter = null"
                  >
                    All
                  </button>
                  <button
                    v-for="dept in departments"
                    :key="dept"
                    class="w-full text-left text-xs px-2 py-1 rounded-lg transition-colors"
                    :class="kb.departmentFilter === dept ? 'text-accent bg-accent/10' : 'text-text-secondary hover:bg-bg-raised'"
                    @click="kb.departmentFilter = dept"
                  >
                    {{ dept }}
                  </button>
                </div>
              </div>

              <div>
                <p class="text-[11px] uppercase tracking-widest font-semibold text-text-muted mb-2">File Type</p>
                <div class="space-y-1">
                  <button
                    v-for="ft in [null, 'pdf', 'docx', 'txt']"
                    :key="ft ?? 'all'"
                    class="w-full text-left text-xs px-2 py-1 rounded-lg transition-colors uppercase"
                    :class="kb.fileTypeFilter === ft ? 'text-accent bg-accent/10' : 'text-text-secondary hover:bg-bg-raised'"
                    @click="kb.fileTypeFilter = ft"
                  >
                    {{ ft ?? 'All' }}
                  </button>
                </div>
              </div>

              <div>
                <p class="text-[11px] uppercase tracking-widest font-semibold text-text-muted mb-2">Status</p>
                <div class="space-y-1">
                  <button
                    v-for="s in [null, 'active', 'inactive'] as const"
                    :key="s ?? 'all'"
                    class="w-full text-left text-xs px-2 py-1 rounded-lg transition-colors capitalize"
                    :class="kb.statusFilter === s ? 'text-accent bg-accent/10' : 'text-text-secondary hover:bg-bg-raised'"
                    @click="kb.statusFilter = s"
                  >
                    {{ s ?? 'All' }}
                  </button>
                </div>
              </div>
            </aside>

            <!-- Document list -->
            <div class="flex-1 min-w-0">
              <p class="text-xs text-text-muted mb-3">{{ filteredDocs.length }} of {{ kb.documents.length }} documents</p>

              <div v-if="kb.isLoading" class="space-y-3" aria-busy="true" aria-label="Loading documents">
                <SkeletonBlock v-for="i in 5" :key="i" height="5rem" class="rounded-xl" />
              </div>

              <div
                v-else-if="filteredDocs.length === 0"
                class="flex flex-col items-center justify-center py-16 text-center"
              >
                <BookOpen class="w-10 h-10 text-text-muted mb-3" aria-hidden="true" />
                <p class="text-text-secondary">No documents found</p>
                <p class="text-sm text-text-muted mt-1">Upload a document to get started</p>
              </div>

              <div v-else class="space-y-2" role="list">
                <DocumentCard
                  v-for="doc in filteredDocs"
                  :key="doc.id"
                  :document="doc"
                  role="listitem"
                  @delete="deleteTarget = doc"
                  @reingest="() => {}"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>
    <template #agent-panel>
      <div class="flex-1" />
    </template>
  </ThreeColumnLayout>

  <!-- Upload modal -->
  <Teleport to="body">
    <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0" enter-to-class="opacity-100">
      <div
        v-if="uploadOpen"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
        role="dialog" aria-modal="true" aria-labelledby="upload-dialog-title"
        @click.self="closeUpload"
      >
        <div class="bg-bg-surface border border-bg-border rounded-2xl p-6 w-full max-w-lg shadow-2xl animate-scale-in">
          <div class="flex items-center justify-between mb-5">
            <h2 id="upload-dialog-title" class="text-base font-semibold text-text-primary">
              {{ activeJob ? `Ingesting: ${selectedFile?.name}` : 'Upload Document' }}
            </h2>
            <button v-if="!activeJob || activeJob.status === 'completed' || activeJob.status === 'failed'"
              class="btn-ghost p-1" aria-label="Close" @click="closeUpload">
              <X class="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          <!-- Ingestion progress -->
          <IngestionProgress v-if="activeJob" :job="activeJob" :file-name="selectedFile?.name ?? ''" />

          <!-- Duplicate warning -->
          <div v-else-if="isDuplicate" class="text-center py-4">
            <p class="text-sm text-warning mb-4">⚠ This document already exists in the knowledge base.</p>
            <div class="flex justify-center gap-3">
              <button class="btn-ghost" @click="isDuplicate = false">← Back</button>
              <button class="btn-primary" @click="isDuplicate = false; handleUpload()">Upload as new version</button>
            </div>
          </div>

          <!-- Upload form -->
          <template v-else>
            <UploadZone class="mb-4" @file="onFileSelected" />
            <div v-if="selectedFile" class="mb-4 p-3 bg-bg-raised rounded-xl flex items-center gap-2">
              <BookOpen class="w-4 h-4 text-accent shrink-0" aria-hidden="true" />
              <span class="text-sm text-text-primary truncate flex-1">{{ selectedFile.name }}</span>
              <button class="btn-ghost p-1" aria-label="Remove file" @click="selectedFile = null">
                <X class="w-3 h-3" aria-hidden="true" />
              </button>
            </div>
            <div class="grid grid-cols-2 gap-3 mb-5">
              <div>
                <label for="doc-title" class="block text-sm font-medium text-text-secondary mb-1.5">Title (optional)</label>
                <input id="doc-title" v-model="title" type="text" class="input-field" placeholder="Auto-generated if blank" />
              </div>
              <div>
                <label for="doc-dept" class="block text-sm font-medium text-text-secondary mb-1.5">Department</label>
                <input id="doc-dept" v-model="department" type="text" class="input-field" placeholder="e.g. Safety, HR" />
              </div>
            </div>
            <div class="flex justify-end gap-3">
              <button class="btn-ghost" @click="closeUpload">Cancel</button>
              <button class="btn-primary" :disabled="!selectedFile" @click="handleUpload">
                Upload & Ingest →
              </button>
            </div>
          </template>
        </div>
      </div>
    </Transition>
  </Teleport>

  <!-- Delete confirm -->
  <ConfirmDialog
    :open="!!deleteTarget"
    title="Delete document?"
    :description="`This removes all ${deleteTarget?.chunk_count ?? 0} chunks of '${deleteTarget?.title}' from the knowledge base. This cannot be undone.`"
    confirm-label="Delete"
    :danger="true"
    @confirm="confirmDelete"
    @cancel="deleteTarget = null"
  />
</template>
