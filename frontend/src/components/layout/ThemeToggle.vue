<script setup lang="ts">
import { Sun, Moon } from 'lucide-vue-next'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
</script>

<template>
  <button
    class="btn-ghost p-2 rounded-lg"
    :aria-label="`Switch to ${ui.theme === 'dark' ? 'light' : 'dark'} mode`"
    @click="ui.toggleTheme()"
  >
    <Transition
      mode="out-in"
      enter-active-class="transition-all duration-200"
      enter-from-class="opacity-0 rotate-90 scale-75"
      enter-to-class="opacity-100 rotate-0 scale-100"
      leave-active-class="transition-all duration-150"
      leave-from-class="opacity-100 rotate-0 scale-100"
      leave-to-class="opacity-0 -rotate-90 scale-75"
    >
      <Sun v-if="ui.theme === 'dark'" class="w-4 h-4 text-text-secondary" aria-hidden="true" />
      <Moon v-else class="w-4 h-4 text-text-secondary" aria-hidden="true" />
    </Transition>
  </button>
</template>
