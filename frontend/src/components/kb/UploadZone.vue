<script setup lang="ts">
import { ref } from 'vue'
import { Upload } from 'lucide-vue-next'

const emit = defineEmits<{ file: [File] }>()
const isDragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

const ACCEPTED = ['.pdf', '.docx', '.txt']

function onDrop(e: DragEvent) {
  e.preventDefault()
  isDragging.value = false
  const file = e.dataTransfer?.files[0]
  if (file && isValid(file)) emit('file', file)
}

function onFileChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (file && isValid(file)) emit('file', file)
}

function isValid(file: File): boolean {
  return ACCEPTED.some(ext => file.name.toLowerCase().endsWith(ext))
}
</script>

<template>
  <div
    class="relative border-2 border-dashed rounded-xl p-8 text-center transition-all cursor-pointer"
    :class="isDragging
      ? 'border-accent bg-accent/5 scale-[1.01]'
      : 'border-bg-border hover:border-accent/50 hover:bg-accent/5'"
    role="button"
    tabindex="0"
    aria-label="Upload document: drag and drop or click to browse"
    @dragover.prevent="isDragging = true"
    @dragleave="isDragging = false"
    @drop="onDrop"
    @click="fileInput?.click()"
    @keydown.enter="fileInput?.click()"
  >
    <input
      ref="fileInput"
      type="file"
      :accept="ACCEPTED.join(',')"
      class="sr-only"
      aria-hidden="true"
      @change="onFileChange"
    />
    <div class="flex flex-col items-center gap-3">
      <div class="p-3 rounded-xl bg-accent/10 ring-1 ring-accent/20">
        <Upload class="w-6 h-6 text-accent" aria-hidden="true" />
      </div>
      <div>
        <p class="text-sm font-medium text-text-primary">
          Drag & drop or <span class="text-accent">browse</span>
        </p>
        <p class="text-xs text-text-muted mt-1">PDF, DOCX, or TXT · Max 50MB</p>
      </div>
    </div>
  </div>
</template>
