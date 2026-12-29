<script setup lang="ts">
import { computed, ref } from "vue";
import { describeError } from "../../api/client";
import { useToast } from "../../composables/useToast";
import { useWorkbenchStore } from "../../stores/workbench";
import DatasetCard from "./DatasetCard.vue";

const store = useWorkbenchStore();
const { showToast } = useToast();

const name = ref("");
const selectedFile = ref<File | null>(null);
const fileInput = ref<HTMLInputElement | null>(null);

const uploadDisabled = computed(
  () => store.importing || store.demoLoading,
);
const demoDisabled = computed(
  () => store.demoLoaded || store.demoLoading || store.importing,
);
const demoLabel = computed(() => {
  if (store.demoLoading) return "载入中…";
  return store.demoLoaded ? "示例已载入" : "载入示例";
});

function onFileChange(event: Event): void {
  const input = event.target as HTMLInputElement;
  selectedFile.value = input.files?.[0] ?? null;
  if (selectedFile.value && !name.value.trim()) {
    name.value = selectedFile.value.name.replace(/\.(csv|json)$/i, "");
  }
}

async function submit(): Promise<void> {
  if (uploadDisabled.value) return;

  const trimmedName = name.value.trim();
  if (!trimmedName) {
    showToast("请填写数据集名称", "error");
    return;
  }
  const file = selectedFile.value;
  if (!file) {
    showToast("请选择 CSV 或 JSON 文件", "error");
    return;
  }
  const extension = file.name.split(".").pop()?.toLowerCase();
  if (extension !== "csv" && extension !== "json") {
    showToast("仅支持 CSV 或 JSON 文件", "error");
    return;
  }

  try {
    const dataset = await store.importDataset(trimmedName, file);
    name.value = "";
    selectedFile.value = null;
    if (fileInput.value) fileInput.value.value = "";
    showToast(
      `已导入「${dataset.name}」：${dataset.row_count} 行 × ${dataset.column_count} 列`,
    );
  } catch (error) {
    showToast(describeError(error), "error");
  }
}

async function loadDemo(): Promise<void> {
  if (demoDisabled.value) return;
  try {
    await store.loadDemo();
    showToast("示例数据已载入，可以直接开始匹配");
  } catch (error) {
    showToast(describeError(error), "error");
  }
}
</script>

<template>
  <article class="panel" aria-labelledby="datasets-title">
    <div class="panel-head">
      <div class="panel-title">
        <span class="step">01</span>
        <h2 id="datasets-title">数据源</h2>
      </div>
      <span class="meta">CSV / JSON · ≤ 20 MB</span>
    </div>

    <form id="upload-form" class="stack" novalidate @submit.prevent="submit">
      <label class="field" for="dataset-name">
        <span>数据集名称</span>
        <input
          id="dataset-name"
          v-model="name"
          type="text"
          maxlength="80"
          placeholder="例如：客户主表"
          autocomplete="off"
          :disabled="uploadDisabled"
        />
      </label>

      <label class="field" for="dataset-file">
        <span>数据文件</span>
        <input
          id="dataset-file"
          ref="fileInput"
          type="file"
          accept=".csv,.json,text/csv,application/json"
          :disabled="uploadDisabled"
          @change="onFileChange"
        />
      </label>

      <div class="form-actions">
        <button class="btn btn-primary" type="submit" :disabled="uploadDisabled">
          {{ store.importing ? "导入中…" : "导入数据集" }}
        </button>
        <button
          class="btn btn-quiet"
          type="button"
          :disabled="demoDisabled"
          @click="loadDemo"
        >
          {{ demoLabel }}
        </button>
      </div>
    </form>

    <div class="divider" aria-hidden="true"></div>

    <div class="section-label">
      <span>已导入</span>
      <span class="count">{{ store.datasets.length }}</span>
    </div>

    <div id="datasets" class="dataset-list" aria-live="polite">
      <div v-if="store.loadingDatasets" class="empty">正在载入数据集…</div>
      <template v-else-if="store.datasets.length">
        <DatasetCard
          v-for="dataset in store.datasets"
          :key="dataset.id"
          :dataset="dataset"
        />
      </template>
      <div v-else class="empty">
        还没有数据集。先导入左侧或右侧数据，或载入示例。
      </div>
    </div>
  </article>
</template>
