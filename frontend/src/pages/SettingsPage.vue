<script setup lang="ts">
import { Settings, User, Palette } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import ThreeColumnLayout from '@/components/layout/ThreeColumnLayout.vue'

const auth = useAuthStore()
const ui = useUiStore()

const roleLabel: Record<string, string> = {
  employee: 'Employee',
  moderator: 'Moderator',
  admin: 'Admin',
}
</script>

<template>
  <ThreeColumnLayout>
    <template #default>
      <div class="flex-1 overflow-y-auto">
        <div class="max-w-2xl mx-auto px-4 md:px-6 py-6">
          <h1 class="text-xl font-semibold text-text-primary flex items-center gap-2 mb-6">
            <Settings class="w-5 h-5 text-accent" aria-hidden="true" /> Settings
          </h1>

          <!-- Profile section -->
          <section class="card mb-4" aria-labelledby="profile-heading">
            <div class="flex items-center gap-2 mb-4">
              <User class="w-4 h-4 text-accent" aria-hidden="true" />
              <h2 id="profile-heading" class="text-sm font-semibold text-text-primary">Profile</h2>
            </div>
            <div class="space-y-3 text-sm">
              <div class="flex items-center justify-between py-2 border-b border-bg-border">
                <span class="text-text-secondary">Name</span>
                <span class="text-text-primary font-medium">{{ auth.user?.full_name ?? '—' }}</span>
              </div>
              <div class="flex items-center justify-between py-2 border-b border-bg-border">
                <span class="text-text-secondary">Email</span>
                <span class="text-text-primary font-mono text-xs">{{ auth.user?.email }}</span>
              </div>
              <div class="flex items-center justify-between py-2 border-b border-bg-border">
                <span class="text-text-secondary">Role</span>
                <span class="badge bg-accent/20 text-accent">{{ roleLabel[auth.user?.role ?? 'employee'] }}</span>
              </div>
              <div class="flex items-center justify-between py-2">
                <span class="text-text-secondary">Department</span>
                <span class="text-text-primary">{{ auth.user?.department ?? '—' }}</span>
              </div>
            </div>
          </section>

          <!-- Preferences section -->
          <section class="card" aria-labelledby="prefs-heading">
            <div class="flex items-center gap-2 mb-4">
              <Palette class="w-4 h-4 text-accent" aria-hidden="true" />
              <h2 id="prefs-heading" class="text-sm font-semibold text-text-primary">Preferences</h2>
            </div>
            <div class="space-y-4 text-sm">
              <!-- Theme -->
              <div class="flex items-center justify-between">
                <div>
                  <p class="text-text-primary font-medium">Theme</p>
                  <p class="text-xs text-text-muted">Choose your preferred appearance</p>
                </div>
                <div class="flex gap-2">
                  <button
                    v-for="t in ['dark', 'light'] as const"
                    :key="t"
                    class="px-3 py-1.5 rounded-lg text-xs font-medium border transition-all capitalize"
                    :class="ui.theme === t
                      ? 'border-accent bg-accent/10 text-accent'
                      : 'border-bg-border text-text-secondary hover:border-accent/40'"
                    @click="ui.setTheme(t)"
                  >
                    {{ t }}
                  </button>
                </div>
              </div>

              <div class="border-t border-bg-border" />

              <!-- Agent panel -->
              <div class="flex items-center justify-between">
                <div>
                  <p class="text-text-primary font-medium">Agent panel</p>
                  <p class="text-xs text-text-muted">Show by default during queries</p>
                </div>
                <button
                  role="switch"
                  :aria-checked="ui.agentPanelOpen"
                  class="relative w-10 h-5 rounded-full transition-colors"
                  :class="ui.agentPanelOpen ? 'bg-accent' : 'bg-bg-border'"
                  @click="ui.toggleAgentPanel()"
                >
                  <span
                    class="absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white shadow transition-transform"
                    :class="ui.agentPanelOpen ? 'translate-x-5' : 'translate-x-0'"
                  />
                </button>
              </div>
            </div>
          </section>
        </div>
      </div>
    </template>
    <template #agent-panel>
      <div class="flex-1" />
    </template>
  </ThreeColumnLayout>
</template>
