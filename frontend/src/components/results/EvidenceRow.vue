<script setup lang="ts">
import { computed } from "vue";
import type { FieldEvidence } from "../../types";
import { formatPercent, valueText } from "../../utils/format";

const props = defineProps<{
  field: string;
  evidence: FieldEvidence;
}>();

const methodLabel = computed(() =>
  props.evidence.method === "exact" ? "完全匹配" : "模糊匹配",
);

const evidenceTitle = computed(
  () =>
    `${methodLabel.value} · 权重 ${props.evidence.weight} · 贡献 ${formatPercent(
      props.evidence.contribution,
    )}`,
);

const leftText = computed(() => valueText(props.evidence.left_value));
const rightText = computed(() => valueText(props.evidence.right_value));
const similarityWidth = computed(
  () =>
    `${Math.max(0, Math.min(1, Number(props.evidence.similarity) || 0)) * 100}%`,
);
</script>

<template>
  <div class="evidence-row">
    <div class="evidence-head">
      <span class="evidence-name" :title="evidenceTitle">
        {{ field }} → {{ evidence.right_field }}
        <em class="evidence-method">{{ methodLabel }}</em>
      </span>
      <span class="evidence-score">
        {{ formatPercent(evidence.similarity) }}
      </span>
    </div>
    <div class="evidence-values">
      <span class="value" :title="leftText">{{ leftText }}</span>
      <span class="value-arrow" aria-hidden="true">↔</span>
      <span class="value" :title="rightText">{{ rightText }}</span>
    </div>
    <div class="evidence-meter">
      <i :style="{ width: similarityWidth }"></i>
    </div>
  </div>
</template>
