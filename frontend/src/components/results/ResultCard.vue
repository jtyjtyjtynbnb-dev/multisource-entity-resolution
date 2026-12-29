<script setup lang="ts">
import { computed } from "vue";
import type { Band, MatchResult, ReviewDecision, ReviewStatus } from "../../types";
import { formatPercent, formatTime } from "../../utils/format";
import EvidenceRow from "./EvidenceRow.vue";

const props = defineProps<{ result: MatchResult }>();

const emit = defineEmits<{
  (event: "review", result: MatchResult, decision: ReviewDecision): void;
}>();

const BAND_LABELS: Record<Band, string> = {
  high: "高置信",
  review: "灰区",
  low: "低置信",
};

const STATUS_LABELS: Record<ReviewStatus, string> = {
  pending: "待复核",
  confirmed: "已确认",
  rejected: "已拒绝",
};

const bandLabel = computed(() => BAND_LABELS[props.result.band]);
const statusLabel = computed(() => STATUS_LABELS[props.result.review_status]);
const scoreWidth = computed(
  () => `${Math.max(0, Math.min(1, Number(props.result.score) || 0)) * 100}%`,
);
const evidenceEntries = computed(() =>
  Object.entries(props.result.evidence ?? {}),
);
const lastAudit = computed(() => {
  const audit = props.result.audit;
  return audit.length ? audit[audit.length - 1] : null;
});
const auditLabel = computed(() =>
  props.result.review_status === "confirmed" ? "已确认" : "已拒绝",
);
const auditTime = computed(() =>
  lastAudit.value ? formatTime(lastAudit.value.at) : "",
);
const cardClasses = computed(() => [
  `band-${props.result.band}`,
  {
    "is-confirmed": props.result.review_status === "confirmed",
    "is-rejected": props.result.review_status === "rejected",
  },
]);
</script>

<template>
  <article
    class="result-card"
    :class="cardClasses"
    :aria-label="`左侧 ${result.left_id} 与右侧 ${result.right_id} 的匹配结果`"
  >
    <div class="result-top">
      <div class="result-pair">
        <span class="pair-id" :title="`左侧第 ${result.left_row} 行`">
          {{ result.left_id || `L${result.left_row}` }}
        </span>
        <span class="pair-arrow" aria-hidden="true">↔</span>
        <span class="pair-id" :title="`右侧第 ${result.right_row} 行`">
          {{ result.right_id || `R${result.right_row}` }}
        </span>
      </div>
      <span class="badge" :class="`badge-${result.band}`">{{ bandLabel }}</span>
    </div>

    <div class="score-line">
      <span class="score-value">{{ formatPercent(result.score) }}</span>
      <span class="review-status" :class="`status-${result.review_status}`">
        {{ statusLabel }}
      </span>
    </div>

    <div class="score-track">
      <i :style="{ width: scoreWidth }"></i>
    </div>

    <div class="evidence-list">
      <EvidenceRow
        v-for="entry in evidenceEntries"
        :key="entry[0]"
        :field="entry[0]"
        :evidence="entry[1]"
      />
    </div>

    <div v-if="lastAudit" class="audit-line">
      <strong>{{ auditLabel }}</strong>
      <span> · {{ lastAudit.reason }}</span>
      <span v-if="auditTime"> · {{ auditTime }}</span>
    </div>

    <div class="result-actions">
      <button
        class="btn btn-sm btn-primary"
        type="button"
        @click="emit('review', result, 'confirm')"
      >
        确认关联
      </button>
      <button
        class="btn btn-sm btn-quiet"
        type="button"
        @click="emit('review', result, 'reject')"
      >
        拒绝
      </button>
    </div>
  </article>
</template>
