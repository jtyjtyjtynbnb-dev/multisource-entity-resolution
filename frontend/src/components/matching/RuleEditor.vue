<script setup lang="ts">
import type { FieldRule } from "../../types";

const props = defineProps<{
  rule: FieldRule;
  index: number;
  leftColumns: string[];
  rightColumns: string[];
  removable: boolean;
  invalid: boolean;
}>();

const emit = defineEmits<{
  (event: "update", index: number, patch: Partial<FieldRule>): void;
  (event: "remove", index: number): void;
}>();

function onLeftChange(event: Event): void {
  emit("update", props.index, {
    left: (event.target as HTMLSelectElement).value,
  });
}

function onRightChange(event: Event): void {
  emit("update", props.index, {
    right: (event.target as HTMLSelectElement).value,
  });
}

function onMethodChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  emit("update", props.index, {
    method: value === "exact" ? "exact" : "jaro_winkler",
  });
}

function onWeightChange(event: Event): void {
  const value = Number((event.target as HTMLInputElement).value);
  emit("update", props.index, {
    weight: Number.isFinite(value) ? value : 0,
  });
}
</script>

<template>
  <div class="rule-row" :class="{ 'is-invalid': invalid }">
    <select
      class="rule-left"
      :value="rule.left"
      aria-label="左侧字段"
      :disabled="!leftColumns.length"
      @change="onLeftChange"
    >
      <option v-for="column in leftColumns" :key="column" :value="column">
        {{ column }}
      </option>
    </select>

    <span class="rule-arrow" aria-hidden="true">↔</span>

    <select
      class="rule-right"
      :value="rule.right"
      aria-label="右侧字段"
      :disabled="!rightColumns.length"
      @change="onRightChange"
    >
      <option v-for="column in rightColumns" :key="column" :value="column">
        {{ column }}
      </option>
    </select>

    <select
      class="rule-method"
      :value="rule.method"
      aria-label="匹配方法"
      @change="onMethodChange"
    >
      <option value="exact">完全匹配</option>
      <option value="jaro_winkler">模糊匹配</option>
    </select>

    <input
      class="rule-weight"
      type="number"
      min="0.01"
      max="1000"
      step="0.05"
      :value="rule.weight"
      aria-label="字段权重"
      @change="onWeightChange"
    />

    <button
      class="icon-btn rule-remove"
      type="button"
      title="删除规则"
      aria-label="删除规则"
      :disabled="!removable"
      @click="emit('remove', index)"
    >
      ×
    </button>
  </div>
</template>
