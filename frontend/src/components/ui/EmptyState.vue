<script setup lang="ts">
defineProps<{
  title: string;
  text: string;
  glyph?: string;
}>();
</script>

<template>
  <div class="empty-state">
    <div class="empty-glyph" aria-hidden="true">{{ glyph || "↔" }}</div>
    <strong>{{ title }}</strong>
    <p>{{ text }}</p>
  </div>
</template>
