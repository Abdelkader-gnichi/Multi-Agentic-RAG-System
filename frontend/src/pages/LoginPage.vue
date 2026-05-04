<script setup lang="ts">
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { Hexagon, Eye, EyeOff, Loader2 } from 'lucide-vue-next'
import { useAuth } from '@/composables/useAuth'

const router = useRouter()
const route = useRoute()
const { login } = useAuth()

const email = ref('')
const password = ref('')
const showPassword = ref(false)
const isLoading = ref(false)
const errorMessage = ref('')

async function handleLogin() {
  if (!email.value || !password.value) {
    errorMessage.value = 'Please enter your email and password.'
    return
  }
  isLoading.value = true
  errorMessage.value = ''
  try {
    await login({ email: email.value, password: password.value })
    const redirect = (route.query.redirect as string) ?? '/chat'
    await router.push(redirect)
  } catch (err) {
    errorMessage.value = err instanceof Error
      ? err.message
      : 'Invalid email or password. Please try again.'
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-bg-base flex items-center justify-center p-4">
    <!-- Background gradient -->
    <div
      class="absolute inset-0 bg-gradient-to-br from-accent/5 via-transparent to-domain-safety/5 pointer-events-none"
      aria-hidden="true"
    />

    <div class="relative w-full max-w-sm">
      <!-- Logo -->
      <div class="flex items-center justify-center gap-3 mb-8">
        <div class="p-2.5 rounded-xl bg-accent/10 ring-1 ring-accent/30">
          <Hexagon class="w-7 h-7 text-accent" aria-hidden="true" />
        </div>
        <div>
          <h1 class="text-xl font-semibold text-text-primary tracking-tight">NexusRAG</h1>
          <p class="text-xs text-text-muted">Multi-Agent Knowledge Assistant</p>
        </div>
      </div>

      <!-- Card -->
      <div class="bg-bg-surface border border-bg-border rounded-2xl p-6 shadow-2xl">
        <h2 class="text-lg font-semibold text-text-primary mb-1">Welcome back</h2>
        <p class="text-sm text-text-secondary mb-6">Sign in to your account</p>

        <form class="space-y-4" @submit.prevent="handleLogin" novalidate>
          <!-- Email -->
          <div>
            <label for="email" class="block text-sm font-medium text-text-secondary mb-1.5">
              Email address
            </label>
            <input
              id="email"
              v-model="email"
              type="email"
              autocomplete="email"
              placeholder="you@company.com"
              class="input-field"
              :disabled="isLoading"
              aria-required="true"
            />
          </div>

          <!-- Password -->
          <div>
            <label for="password" class="block text-sm font-medium text-text-secondary mb-1.5">
              Password
            </label>
            <div class="relative">
              <input
                id="password"
                v-model="password"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="current-password"
                placeholder="••••••••"
                class="input-field pr-10"
                :disabled="isLoading"
                aria-required="true"
              />
              <button
                type="button"
                class="absolute right-3 top-1/2 -translate-y-1/2 text-text-muted hover:text-text-secondary transition-colors"
                :aria-label="showPassword ? 'Hide password' : 'Show password'"
                @click="showPassword = !showPassword"
              >
                <component :is="showPassword ? EyeOff : Eye" class="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          </div>

          <!-- Error -->
          <Transition
            enter-active-class="transition-all duration-200"
            enter-from-class="opacity-0 -translate-y-1"
            enter-to-class="opacity-100 translate-y-0"
          >
            <p
              v-if="errorMessage"
              class="text-sm text-danger flex items-center gap-2"
              role="alert"
              aria-live="polite"
            >
              <span class="w-1 h-1 rounded-full bg-danger inline-block shrink-0" aria-hidden="true" />
              {{ errorMessage }}
            </p>
          </Transition>

          <!-- Submit -->
          <button
            type="submit"
            class="btn-primary w-full py-2.5 mt-2"
            :disabled="isLoading"
          >
            <Loader2 v-if="isLoading" class="w-4 h-4 animate-spin" aria-hidden="true" />
            <span>{{ isLoading ? 'Signing in…' : 'Sign in' }}</span>
          </button>
        </form>
      </div>

      <p class="text-center text-xs text-text-muted mt-6">
        Secured by NexusRAG · Enterprise Knowledge Platform
      </p>
    </div>
  </div>
</template>
