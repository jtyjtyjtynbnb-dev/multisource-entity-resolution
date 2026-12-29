<script setup lang="ts">
import { useToast } from "../../composables/useToast";

const { message, tone, visible } = useToast();
</script>

<template>
  <div
    class="toast"
    :class="{ 'is-visible': visible, 'is-error': tone === 'error' }"
    role="status"
    aria-live="polite"
  >
    {{ message }}
  </div>
</template>
