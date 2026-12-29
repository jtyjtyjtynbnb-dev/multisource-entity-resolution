<script setup lang="ts">
import { computed } from "vue";
import type { Dataset } from "../../types";
import { formatPercent } from "../../utils/format";

const props = defineProps<{ dataset: Dataset }>();

const missingEntries = computed(() =>
  Object.entries(props.dataset.quality.missing).sort(
    ([, left], [, right]) => right - left,
  ),
);

const missingLabel = computed(() => {
  const worst = missingEntries.value[0];
  return worst ? `缺失 ${formatPercent(worst[1])}` : "缺失 —";
});

const missingTitle = computed(
  () =>
    missingEntries.value
      .map(([column, rate]) => `${column}: ${formatPercent(rate)}`)
      .join("\n") || "无字段统计",
);
</script>

<template>
  <div class="dataset-card">
    <div>
      <strong>{{ dataset.name }}</strong>
      <small>
        {{ dataset.filename || "未命名文件" }} · {{ dataset.row_count }} 行 ×
        {{ dataset.column_count }} 列
      </small>
    </div>
    <div class="dataset-quality">
      <span :title="missingTitle">{{ missingLabel }}</span>
      <span>重复 {{ dataset.quality.duplicate_rows }}</span>
    </div>
  </div>
</template>
