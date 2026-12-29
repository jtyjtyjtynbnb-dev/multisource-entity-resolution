<script setup lang="ts">
import { useWorkbenchStore } from "../../stores/workbench";

const store = useWorkbenchStore();
</script>

<template>
  <header class="masthead">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">ER</div>
      <div class="brand-copy">
        <p class="eyebrow">MULTI-SOURCE RECORD LINKAGE</p>
        <h1>多源数据关联建模软件</h1>
      </div>
    </div>
    <div class="masthead-meta" aria-label="运行状态">
      <span class="status-dot" aria-hidden="true"></span>
      <span>本机运行</span>
      <span class="meta-divider" aria-hidden="true"></span>
      <span>内存存储 · v0.2</span>
      <template v-if="store.datasets.length">
        <span class="meta-divider" aria-hidden="true"></span>
        <span>{{ store.datasets.length }} 个数据集</span>
      </template>
    </div>
  </header>
</template>
