<script setup lang="ts">
import { ref } from 'vue'
import { onClickOutside } from '@vueuse/core'
import { FileText, File, MoreVertical, Trash2, RefreshCw, Eye } from 'lucide-vue-next'
import type { DocumentResponse } from '@/types'
import { colors } from '@/assets/colors'

const props = defineProps<{ document: DocumentResponse }>()
const emit = defineEmits<{ delete: []; reingest: [] }>()

const menuOpen = ref(false)
const menuEl = ref<HTMLElement | null>(null)
onClickOutside(menuEl, () => { menuOpen.value = false })

const fileIcon = { pdf: FileText, docx: File, txt: File }

function formatSize(bytes: number | null): string {
  if (!bytes) return '—'
  if (bytes < 1024) return `${bytes}B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`
  return `${(bytes / 1024 / 1024).toFixed(1)}MB`
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString([], { dateStyle: 'medium' })
}

const deptColor = props.document.department
  ? colors.domain[props.document.department.toLowerCase() as keyof typeof colors.domain] ?? colors.status.info
  : colors.text.muted
</script>

<template>
  <div
    class="card flex items-start gap-3 hover:border-accent/30 transition-colors"
    :aria-label="`Document: ${document.title}`"
  >
    <!-- File icon -->
    <div class="p-2 rounded-lg bg-bg-raised shrink-0 mt-0.5">
      <component
        :is="fileIcon[document.file_type as keyof typeof fileIcon] ?? File"
        class="w-4 h-4 text-accent"
        aria-hidden="true"
      />
    </div>

    <!-- Content -->
    <div class="flex-1 min-w-0">
      <div class="flex items-start justify-between gap-2">
        <p class="text-sm font-medium text-text-primary truncate">{{ document.title }}</p>
        <!-- Menu -->
        <div ref="menuEl" class="relative shrink-0">
          <button
            class="btn-ghost p-1"
            :aria-label="`Options for ${document.title}`"
            :aria-expanded="menuOpen"
            @click="menuOpen = !menuOpen"
          >
            <MoreVertical class="w-4 h-4" aria-hidden="true" />
          </button>
          <Transition
            enter-active-class="transition-all duration-150"
            enter-from-class="opacity-0 scale-95"
            enter-to-class="opacity-100 scale-100"
          >
            <div
              v-if="menuOpen"
              class="absolute right-0 top-6 bg-bg-surface border border-bg-border rounded-xl shadow-xl p-1 w-40 z-10"
            >
              <button
                class="w-full flex items-center gap-2 px-3 py-2 text-xs text-text-secondary
                       hover:text-text-primary hover:bg-bg-raised rounded-lg transition-colors"
                @click="menuOpen = false"
              >
                <Eye class="w-3.5 h-3.5" aria-hidden="true" /> View chunks
              </button>
              <button
                class="w-full flex items-center gap-2 px-3 py-2 text-xs text-text-secondary
                       hover:text-text-primary hover:bg-bg-raised rounded-lg transition-colors"
                @click="emit('reingest'); menuOpen = false"
              >
                <RefreshCw class="w-3.5 h-3.5" aria-hidden="true" /> Re-ingest
              </button>
              <button
                class="w-full flex items-center gap-2 px-3 py-2 text-xs text-danger
                       hover:bg-danger/10 rounded-lg transition-colors"
                @click="emit('delete'); menuOpen = false"
              >
                <Trash2 class="w-3.5 h-3.5" aria-hidden="true" /> Delete
              </button>
            </div>
          </Transition>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1.5 text-xs text-text-muted">
        <span
          v-if="document.department"
          class="badge px-1.5 py-0 text-[10px]"
          :style="{ backgroundColor: `${deptColor}20`, color: deptColor }"
        >
          {{ document.department }}
        </span>
        <span>{{ formatSize(document.file_size_bytes) }}</span>
        <span>{{ document.chunk_count }} chunks</span>
        <span>v{{ document.version }}</span>
        <span>{{ formatDate(document.created_at) }}</span>
        <span
          class="badge px-1.5 py-0 text-[10px]"
          :class="document.is_active ? 'bg-success/20 text-success' : 'bg-bg-raised text-text-muted'"
        >
          {{ document.is_active ? '● Active' : 'Inactive' }}
        </span>
      </div>
    </div>
  </div>
</template>
