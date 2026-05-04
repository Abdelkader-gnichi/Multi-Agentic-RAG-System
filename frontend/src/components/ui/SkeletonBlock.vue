<script setup lang="ts">
defineProps<{
  class?: string
  height?: string
  width?: string
}>()
</script>

<template>
  <div
    class="skeleton rounded"
    :class="$props.class"
    :style="{ height: height ?? '1rem', width: width ?? '100%' }"
    aria-hidden="true"
  />
</template>
