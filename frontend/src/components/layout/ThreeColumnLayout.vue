<script setup lang="ts">
import { ref, computed } from 'vue'
import { Menu } from 'lucide-vue-next'
import { useUiStore } from '@/stores/ui'
import { useBreakpoints, breakpointsTailwind } from '@vueuse/core'
import AppSidebar from './AppSidebar.vue'

const ui = useUiStore()
const bp = useBreakpoints(breakpointsTailwind)
const isMobile = bp.smaller('md')
const isTablet = bp.between('md', 'xl')
const mobileDrawerOpen = ref(false)

const showAgentPanel = computed(() =>
  !isMobile.value && ui.agentPanelOpen,
)
</script>

<template>
  <div class="flex h-screen overflow-hidden bg-bg-base">
    <!-- Mobile backdrop -->
    <Transition
      enter-active-class="transition-opacity duration-200"
      enter-from-class="opacity-0"
      enter-to-class="opacity-100"
      leave-active-class="transition-opacity duration-150"
      leave-from-class="opacity-100"
      leave-to-class="opacity-0"
    >
      <div
        v-if="isMobile && mobileDrawerOpen"
        class="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm"
        aria-hidden="true"
        @click="mobileDrawerOpen = false"
      />
    </Transition>

    <!-- Sidebar: desktop always visible, mobile as drawer -->
    <Transition
      enter-active-class="transition-transform duration-200 ease-out"
      enter-from-class="-translate-x-full"
      enter-to-class="translate-x-0"
      leave-active-class="transition-transform duration-150 ease-in"
      leave-from-class="translate-x-0"
      leave-to-class="-translate-x-full"
    >
      <div
        v-show="!isMobile || mobileDrawerOpen"
        class="shrink-0"
        :class="[
          isMobile
            ? 'fixed inset-y-0 left-0 z-50 w-72 animate-slide-in-left'
            : isTablet
              ? 'w-12'
              : 'w-64',
        ]"
      >
        <AppSidebar
          :mobile="isMobile"
          @close="mobileDrawerOpen = false"
        />
      </div>
    </Transition>

    <!-- Main content -->
    <div class="flex-1 flex flex-col min-w-0 overflow-hidden">
      <!-- Mobile top bar -->
      <div
        v-if="isMobile"
        class="flex items-center gap-3 px-4 py-3 border-b border-bg-border bg-bg-surface shrink-0"
      >
        <button
          class="btn-ghost p-2"
          aria-label="Open navigation menu"
          @click="mobileDrawerOpen = true"
        >
          <Menu class="w-5 h-5" aria-hidden="true" />
        </button>
        <slot name="header" />
      </div>

      <div class="flex flex-1 overflow-hidden">
        <!-- Center: main slot -->
        <main class="flex-1 min-w-0 overflow-hidden flex flex-col">
          <slot />
        </main>

        <!-- Right: agent panel -->
        <Transition
          enter-active-class="transition-all duration-200 ease-out"
          enter-from-class="translate-x-full opacity-0 w-0"
          enter-to-class="translate-x-0 opacity-100"
          leave-active-class="transition-all duration-150 ease-in"
          leave-from-class="translate-x-0 opacity-100"
          leave-to-class="translate-x-full opacity-0 w-0"
        >
          <aside
            v-if="showAgentPanel"
            class="w-80 xl:w-96 shrink-0 border-l border-bg-border overflow-hidden flex flex-col"
            aria-label="Agent activity panel"
          >
            <slot name="agent-panel" />
          </aside>
        </Transition>
      </div>
    </div>

    <!-- Mobile bottom sheet for agent panel -->
    <Transition
      enter-active-class="transition-transform duration-300 ease-out"
      enter-from-class="translate-y-full"
      enter-to-class="translate-y-0"
      leave-active-class="transition-transform duration-200 ease-in"
      leave-from-class="translate-y-0"
      leave-to-class="translate-y-full"
    >
      <div
        v-if="isMobile && ui.agentPanelOpen"
        class="fixed bottom-0 inset-x-0 z-30 h-[60vh] bg-bg-surface border-t border-bg-border rounded-t-2xl shadow-2xl flex flex-col"
        aria-label="Agent activity panel"
      >
        <!-- Pull handle -->
        <div
          class="flex justify-center pt-2 pb-1 shrink-0 cursor-pointer"
          @click="ui.toggleAgentPanel()"
        >
          <div class="w-10 h-1 rounded-full bg-bg-border" aria-hidden="true" />
        </div>
        <slot name="agent-panel" />
      </div>
    </Transition>
  </div>
</template>
