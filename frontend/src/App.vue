<script setup lang="ts">
import { onMounted } from "vue";
import { RouterView } from "vue-router";
import AppFooter from "./components/layout/AppFooter.vue";
import AppHeader from "./components/layout/AppHeader.vue";
import AppToast from "./components/layout/AppToast.vue";
import { describeError } from "./api/client";
import { useToast } from "./composables/useToast";
import { useWorkbenchStore } from "./stores/workbench";

const store = useWorkbenchStore();
const { showToast } = useToast();

onMounted(async () => {
  try {
    await store.loadDatasets();
  } catch (error) {
    showToast(describeError(error), "error");
  }
});
</script>

<template>
  <AppHeader />
  <RouterView />
  <AppFooter />
  <AppToast />
</template>
