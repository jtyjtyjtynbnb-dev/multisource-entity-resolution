<script setup lang="ts">
import { computed, ref } from "vue";
import { describeError } from "../../api/client";
import { useToast } from "../../composables/useToast";
import { useWorkbenchStore } from "../../stores/workbench";
import type { FieldRule } from "../../types";
import RuleEditor from "./RuleEditor.vue";

const store = useWorkbenchStore();
const { showToast } = useToast();

const status = ref("");
const statusTone = ref<"info" | "ok" | "error">("info");

const leftColumns = computed(() => store.leftDataset?.columns ?? []);
const rightColumns = computed(() => store.rightDataset?.columns ?? []);
const hasDatasets = computed(
  () => Boolean(store.leftDataset) && Boolean(store.rightDataset),
);
const canAddRule = computed(() => store.canAddRule && !store.isBusy);

const blockingHint = computed(() => {
  if (!store.leftDataset || !store.rightDataset) {
    return "选择两侧数据集后可配置";
  }
  if (!store.commonFields.length) {
    return "两侧没有共同字段，无法生成候选";
  }
  return "只在相同键内比较";
});

function setStatus(message: string, tone: "info" | "ok" | "error" = "info"): void {
  status.value = message;
  statusTone.value = tone;
}

function onLeftChange(event: Event): void {
  if (store.isBusy) return;
  store.setLeftDataset((event.target as HTMLSelectElement).value);
  setStatus("");
}

function onRightChange(event: Event): void {
  if (store.isBusy) return;
  store.setRightDataset((event.target as HTMLSelectElement).value);
  setStatus("");
}

function onBlockingChange(event: Event): void {
  store.setBlockingField((event.target as HTMLSelectElement).value);
  setStatus("");
}

function onRuleUpdate(index: number, patch: Partial<FieldRule>): void {
  store.updateRule(index, patch);
  setStatus("");
}

function onRuleRemove(index: number): void {
  store.removeRule(index);
  setStatus("");
}

function addRule(): void {
  if (!store.addRule()) {
    showToast("没有可添加的左侧字段", "error");
  }
}

async function run(): Promise<void> {
  if (!store.canRun) return;
  setStatus("正在生成候选并计算字段证据…");
  try {
    const created = await store.runMatch();
    if (created.result_count) {
      setStatus(
        `完成：${created.result_count} 条候选，其中 ${created.band_counts.high} 条高置信、${created.band_counts.review} 条灰区。`,
        "ok",
      );
    } else {
      setStatus("完成：没有生成候选，请检查阻塞字段的取值。", "ok");
    }
  } catch (error) {
    const message = describeError(error);
    setStatus(message, "error");
    showToast(message, "error");
  }
}
</script>

<template>
  <article class="panel" aria-labelledby="config-title">
    <div class="panel-head">
      <div class="panel-title">
        <span class="step">02</span>
        <h2 id="config-title">匹配配置</h2>
      </div>
      <span class="meta">字段加权相似度</span>
    </div>

    <div class="grid-2">
      <label class="field" for="left-dataset">
        <span>左侧数据集</span>
        <select
          id="left-dataset"
          :value="store.leftId"
          :disabled="store.isBusy || !store.datasets.length"
          @change="onLeftChange"
        >
          <option v-if="!store.datasets.length" value="">请先导入数据集</option>
          <option
            v-for="dataset in store.datasets"
            :key="dataset.id"
            :value="dataset.id"
          >
            {{ dataset.name }} · {{ dataset.row_count }} 行
          </option>
        </select>
      </label>

      <label class="field" for="right-dataset">
        <span>右侧数据集</span>
        <select
          id="right-dataset"
          :value="store.rightId"
          :disabled="store.isBusy || !store.datasets.length"
          @change="onRightChange"
        >
          <option v-if="!store.datasets.length" value="">请先导入数据集</option>
          <option
            v-for="dataset in store.datasets"
            :key="dataset.id"
            :value="dataset.id"
          >
            {{ dataset.name }} · {{ dataset.row_count }} 行
          </option>
        </select>
      </label>
    </div>

    <label class="field" for="blocking-field">
      <span>阻塞字段 <em>{{ blockingHint }}</em></span>
      <select
        id="blocking-field"
        :value="store.blockingField"
        :disabled="store.isBusy || !store.commonFields.length"
        @change="onBlockingChange"
      >
        <option v-if="!store.commonFields.length" value="">
          {{
            hasDatasets ? "两侧没有共同字段" : "请选择两侧数据集"
          }}
        </option>
        <option
          v-for="field in store.commonFields"
          :key="field"
          :value="field"
        >
          {{ field }}
        </option>
      </select>
    </label>

    <div class="section-label rules-label">
      <span>字段规则</span>
      <button
        type="button"
        class="link-btn"
        :disabled="!canAddRule"
        @click="addRule"
      >
        + 添加规则
      </button>
    </div>

    <p class="rules-hint">
      完全匹配：规范化后完全一致；模糊匹配：按 Jaro-Winkler 计算相似度。
    </p>

    <div v-if="!hasDatasets" class="empty">请先选择两侧数据集。</div>
    <div v-else-if="!store.rules.length" class="empty">
      尚未配置字段规则，点击右上角添加。
    </div>
    <div v-else class="rules">
      <RuleEditor
        v-for="(rule, index) in store.rules"
        :key="index"
        :rule="rule"
        :index="index"
        :left-columns="leftColumns"
        :right-columns="rightColumns"
        :removable="store.rules.length > 1"
        :invalid="store.duplicateRuleFields.has(rule.left)"
        @update="onRuleUpdate"
        @remove="onRuleRemove"
      />
    </div>

    <div class="grid-2">
      <label class="field" for="high-threshold">
        <span>高置信阈值</span>
        <input
          id="high-threshold"
          v-model.number="store.highThreshold"
          type="number"
          min="0"
          max="1"
          step="0.01"
          inputmode="decimal"
        />
      </label>
      <label class="field" for="review-threshold">
        <span>复核阈值</span>
        <input
          id="review-threshold"
          v-model.number="store.reviewThreshold"
          type="number"
          min="0"
          max="1"
          step="0.01"
          inputmode="decimal"
        />
      </label>
    </div>

    <button
      class="btn btn-primary btn-block"
      type="button"
      :disabled="!store.canRun"
      @click="run"
    >
      {{ store.matching ? "匹配中…" : "开始匹配" }}
    </button>
    <p
      class="run-status"
      :class="{ 'is-error': statusTone === 'error', 'is-ok': statusTone === 'ok' }"
      role="status"
    >
      {{ status }}
    </p>
  </article>
</template>
