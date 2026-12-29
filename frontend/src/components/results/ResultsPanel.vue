<script setup lang="ts">
import { ref } from "vue";
import { useToast } from "../../composables/useToast";
import { useWorkbenchStore } from "../../stores/workbench";
import type { MatchResult, ResultFilter, ReviewDecision } from "../../types";
import EmptyState from "../ui/EmptyState.vue";
import ResultCard from "./ResultCard.vue";
import ReviewDialog from "./ReviewDialog.vue";

const store = useWorkbenchStore();
const { showToast } = useToast();

const reviewTarget = ref<MatchResult | null>(null);
const reviewDecision = ref<ReviewDecision>("confirm");

const filterOptions: Array<{ value: ResultFilter; label: string }> = [
  { value: "all", label: "全部" },
  { value: "high", label: "高置信" },
  { value: "review", label: "灰区" },
  { value: "low", label: "低置信" },
  { value: "reviewed", label: "已复核" },
];

function openReview(result: MatchResult, decision: ReviewDecision): void {
  reviewTarget.value = result;
  reviewDecision.value = decision;
}

function closeReview(): void {
  reviewTarget.value = null;
}

function onReviewed(result: MatchResult): void {
  showToast(
    result.review_status === "confirmed" ? "已记录确认" : "已记录拒绝",
  );
}

function exportRun(): void {
  if (!store.exportUrl) return;
  window.location.href = store.exportUrl;
}
</script>

<template>
  <article class="panel panel-wide" aria-labelledby="results-title">
    <div class="panel-head">
      <div class="panel-title">
        <span class="step">03</span>
        <h2 id="results-title">结果与证据</h2>
      </div>
      <button
        id="export-btn"
        class="btn btn-quiet"
        type="button"
        :disabled="!store.run"
        @click="exportRun"
      >
        导出 CSV
      </button>
    </div>

    <div v-if="store.run" class="summary">
      <div class="summary-item">
        <small>候选对</small>
        <strong>{{ store.summary.total }}</strong>
      </div>
      <div class="summary-item">
        <small>高置信</small>
        <strong>{{ store.summary.high }}</strong>
      </div>
      <div class="summary-item">
        <small>灰区 / 低置信</small>
        <strong>{{ store.summary.review }}</strong>
      </div>
      <div class="summary-item">
        <small>已复核</small>
        <strong>{{ store.summary.reviewed }}</strong>
      </div>
    </div>

    <div v-if="store.run?.result_count" class="filters">
      <button
        v-for="option in filterOptions"
        :key="option.value"
        class="filter-chip"
        :class="{ 'is-active': store.filter === option.value }"
        type="button"
        @click="store.setFilter(option.value)"
      >
        {{ option.label }} <span>{{ store.filterCounts[option.value] }}</span>
      </button>
    </div>

    <div class="results">
      <EmptyState
        v-if="!store.run"
        title="还没有匹配结果"
        text="导入两侧数据、配置字段规则后开始匹配，字段级相似度会显示在这里。"
      />
      <EmptyState
        v-else-if="!store.run.result_count"
        title="没有生成候选"
        text="两侧数据在阻塞字段上没有相同的非空取值，请检查字段或换一个阻塞键。"
      />
      <EmptyState
        v-else-if="!store.visibleResults.length"
        title="当前筛选下没有结果"
        text="换一个筛选条件看看。"
      />
      <template v-else>
        <ResultCard
          v-for="result in store.visibleResults"
          :key="result.id"
          :result="result"
          @review="openReview"
        />
      </template>
    </div>

    <ReviewDialog
      v-if="reviewTarget"
      :result="reviewTarget"
      :decision="reviewDecision"
      @close="closeReview"
      @reviewed="onReviewed"
    />
  </article>
</template>
