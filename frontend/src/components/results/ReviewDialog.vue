<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { describeError } from "../../api/client";
import { useWorkbenchStore } from "../../stores/workbench";
import type { Band, MatchResult, ReviewDecision } from "../../types";
import { formatPercent } from "../../utils/format";

const props = defineProps<{
  result: MatchResult;
  decision: ReviewDecision;
}>();

const emit = defineEmits<{
  (event: "close"): void;
  (event: "reviewed", result: MatchResult): void;
}>();

const BAND_LABELS: Record<Band, string> = {
  high: "高置信",
  review: "灰区",
  low: "低置信",
};

const store = useWorkbenchStore();
const dialogEl = ref<HTMLDialogElement | null>(null);
const reasonInput = ref<HTMLTextAreaElement | null>(null);
const reason = ref("");
const error = ref("");
const submitting = ref(false);

const title = computed(() =>
  props.decision === "confirm" ? "确认关联" : "拒绝关联",
);
const actionLabel = computed(() =>
  props.decision === "confirm" ? "确认并记录" : "拒绝并记录",
);
const bandLabel = computed(() => BAND_LABELS[props.result.band]);

onMounted(() => {
  dialogEl.value?.showModal();
  requestAnimationFrame(() => reasonInput.value?.focus());
});

function close(): void {
  if (submitting.value) return;
  dialogEl.value?.close();
}

function onDialogClose(): void {
  emit("close");
}

function onBackdropClick(event: MouseEvent): void {
  if (event.target === dialogEl.value) close();
}

function onCancel(event: Event): void {
  if (submitting.value) event.preventDefault();
}

async function submit(): Promise<void> {
  if (submitting.value) return;
  const trimmed = reason.value.trim();
  if (trimmed.length < 2) {
    error.value = "请填写至少 2 个字符的复核理由";
    reasonInput.value?.focus();
    return;
  }

  submitting.value = true;
  error.value = "";
  try {
    const updated = await store.reviewResult(
      props.result.id,
      props.decision,
      trimmed,
    );
    emit("reviewed", updated);
    dialogEl.value?.close();
  } catch (submitError) {
    error.value = describeError(submitError);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <dialog
    ref="dialogEl"
    class="dialog"
    aria-labelledby="review-dialog-title"
    @close="onDialogClose"
    @cancel="onCancel"
    @click="onBackdropClick"
  >
    <div class="dialog-form">
      <div class="dialog-head">
        <div>
          <p class="kicker">MANUAL REVIEW</p>
          <h3 id="review-dialog-title">{{ title }}</h3>
        </div>
        <button
          class="icon-btn"
          type="button"
          aria-label="关闭"
          :disabled="submitting"
          @click="close"
        >
          ×
        </button>
      </div>

      <div class="review-context">
        <div class="review-pair">
          {{ result.left_id }} ↔ {{ result.right_id }}
        </div>
        <span>
          {{ bandLabel }} · 总分 {{ formatPercent(result.score) }} · 左侧第
          {{ result.left_row }} 行 / 右侧第 {{ result.right_row }} 行
        </span>
        <span>阻塞键：{{ result.blocking_key || "—" }}</span>
      </div>

      <label class="field" for="review-reason">
        <span>复核理由</span>
        <textarea
          id="review-reason"
          ref="reasonInput"
          v-model="reason"
          rows="3"
          maxlength="500"
          placeholder="例如：姓名与邮箱一致，人工核验为同一客户"
          @keydown.ctrl.enter.prevent="submit"
        ></textarea>
      </label>

      <p v-if="error" class="form-error">{{ error }}</p>

      <div class="dialog-actions">
        <button
          class="btn btn-quiet"
          type="button"
          :disabled="submitting"
          @click="close"
        >
          取消
        </button>
        <button
          class="btn btn-primary"
          type="button"
          :disabled="submitting"
          @click="submit"
        >
          {{ submitting ? "提交中…" : actionLabel }}
        </button>
      </div>
    </div>
  </dialog>
</template>
