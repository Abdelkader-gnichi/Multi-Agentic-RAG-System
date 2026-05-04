<script setup lang="ts">
import { onMounted } from 'vue'
import { RouterView } from 'vue-router'
import { useUiStore } from '@/stores/ui'
import { useAuth } from '@/composables/useAuth'
import ToastContainer from '@/components/ui/ToastContainer.vue'

const ui = useUiStore()
const { tryRestoreSession } = useAuth()

onMounted(async () => {
  ui.initTheme()
  ui.initAgentPanel()
  await tryRestoreSession()
})
</script>

<template>
  <div class="min-h-screen bg-bg-base text-text-primary font-sans">
    <RouterView />
    <ToastContainer />
  </div>
</template>
