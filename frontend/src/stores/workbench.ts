import { computed, ref } from "vue";
import { defineStore } from "pinia";
import { api, loadSampleText } from "../api/client";
import {
  buildDefaultRules,
  commonColumns,
  duplicateLeftFields,
  preferredBlockingField,
  validateConfiguration,
} from "../domain/rules";
import type {
  Dataset,
  FieldRule,
  MatchRun,
  ResultFilter,
  ReviewDecision,
} from "../types";

const SAMPLE_LEFT = "customers_left.csv";
const SAMPLE_RIGHT = "customers_right.csv";

export const useWorkbenchStore = defineStore("workbench", () => {
  const datasets = ref<Dataset[]>([]);
  const leftId = ref("");
  const rightId = ref("");
  const blockingField = ref("");
  const rules = ref<FieldRule[]>([]);
  const highThreshold = ref(0.86);
  const reviewThreshold = ref(0.65);
  const run = ref<MatchRun | null>(null);
  const filter = ref<ResultFilter>("all");

  const loadingDatasets = ref(false);
  const importing = ref(false);
  const demoLoading = ref(false);
  const matching = ref(false);
  const reviewing = ref(false);
  const demoLoaded = ref(false);

  let lastConfigKey = "";

  const leftDataset = computed<Dataset | null>(
    () => datasets.value.find((dataset) => dataset.id === leftId.value) ?? null,
  );
  const rightDataset = computed<Dataset | null>(
    () => datasets.value.find((dataset) => dataset.id === rightId.value) ?? null,
  );
  const commonFields = computed(() =>
    commonColumns(leftDataset.value, rightDataset.value),
  );

  const isBusy = computed(
    () =>
      loadingDatasets.value ||
      importing.value ||
      demoLoading.value ||
      matching.value ||
      reviewing.value,
  );

  const canRun = computed(() => {
    if (isBusy.value) return false;
    const left = leftDataset.value;
    const right = rightDataset.value;
    if (!left || !right || !commonFields.value.length || !blockingField.value) {
      return false;
    }
    if (!rules.value.length) return false;
    return rules.value.every(
      (rule) =>
        left.columns.includes(rule.left) && right.columns.includes(rule.right),
    );
  });

  const canAddRule = computed(() => {
    const left = leftDataset.value;
    if (!left || rules.value.length >= 20) return false;
    const used = new Set(rules.value.map((rule) => rule.left));
    return left.columns.some((column) => !used.has(column));
  });

  const duplicateRuleFields = computed(() => duplicateLeftFields(rules.value));

  const reviewedCount = computed(
    () =>
      run.value?.results.filter(
        (result) => result.review_status !== "pending",
      ).length ?? 0,
  );

  const summary = computed(() => {
    const current = run.value;
    return {
      total: current?.result_count ?? 0,
      high: current?.band_counts.high ?? 0,
      review:
        (current?.band_counts.review ?? 0) + (current?.band_counts.low ?? 0),
      reviewed: reviewedCount.value,
    };
  });

  const filterCounts = computed<Record<ResultFilter, number>>(() => {
    const results = run.value?.results ?? [];
    return {
      all: results.length,
      high: results.filter((result) => result.band === "high").length,
      review: results.filter((result) => result.band === "review").length,
      low: results.filter((result) => result.band === "low").length,
      reviewed: results.filter((result) => result.review_status !== "pending")
        .length,
    };
  });

  const visibleResults = computed(() => {
    const results = [...(run.value?.results ?? [])].sort(
      (a, b) => b.score - a.score,
    );
    if (filter.value === "all") return results;
    if (filter.value === "reviewed") {
      return results.filter((result) => result.review_status !== "pending");
    }
    return results.filter((result) => result.band === filter.value);
  });

  const exportUrl = computed(() =>
    run.value ? api.exportUrl(run.value.id) : "",
  );

  function ensureDatasetSelections(): void {
    if (!datasets.value.some((dataset) => dataset.id === leftId.value)) {
      leftId.value = datasets.value[0]?.id ?? "";
    }
    if (!datasets.value.some((dataset) => dataset.id === rightId.value)) {
      rightId.value =
        datasets.value.find((dataset) => dataset.id !== leftId.value)?.id ??
        leftId.value;
    }
  }

  function syncConfiguration(rebuild = false): void {
    const left = leftDataset.value;
    const right = rightDataset.value;
    const common = commonColumns(left, right);

    blockingField.value = common.length
      ? preferredBlockingField(common, blockingField.value)
      : "";

    const key = `${leftId.value}|${rightId.value}`;
    if (rebuild || key !== lastConfigKey) {
      lastConfigKey = key;
      rules.value = buildDefaultRules(left, right, blockingField.value);
      return;
    }

    rules.value = rules.value.filter(
      (rule) =>
        Boolean(left && right) &&
        Boolean(left?.columns.includes(rule.left)) &&
        Boolean(right?.columns.includes(rule.right)),
    );
    if (!rules.value.length) {
      rules.value = buildDefaultRules(left, right, blockingField.value);
    }
  }

  async function loadDatasets(): Promise<void> {
    loadingDatasets.value = true;
    try {
      datasets.value = await api.listDatasets();
      ensureDatasetSelections();
      syncConfiguration(true);
    } finally {
      loadingDatasets.value = false;
    }
  }

  async function importDataset(name: string, file: File): Promise<Dataset> {
    importing.value = true;
    try {
      const dataset = await api.importDataset(name, file);
      const previousCount = datasets.value.length;
      datasets.value = [...datasets.value, dataset];
      if (previousCount === 0) {
        leftId.value = dataset.id;
        rightId.value = "";
      } else if (previousCount === 1 && rightId.value === leftId.value) {
        rightId.value = dataset.id;
      }
      ensureDatasetSelections();
      syncConfiguration(true);
      return dataset;
    } finally {
      importing.value = false;
    }
  }

  async function loadDemo(): Promise<void> {
    if (demoLoaded.value) return;
    demoLoading.value = true;
    try {
      const [leftText, rightText] = await Promise.all([
        loadSampleText(SAMPLE_LEFT),
        loadSampleText(SAMPLE_RIGHT),
      ]);

      const left = await api.importDataset(
        "示例 · 客户主表",
        new File([leftText], SAMPLE_LEFT, { type: "text/csv" }),
      );
      datasets.value = [...datasets.value, left];

      const right = await api.importDataset(
        "示例 · 客户名单",
        new File([rightText], SAMPLE_RIGHT, { type: "text/csv" }),
      );
      datasets.value = [...datasets.value, right];

      leftId.value = left.id;
      rightId.value = right.id;
      demoLoaded.value = true;
      ensureDatasetSelections();
      syncConfiguration(true);
    } catch (error) {
      // If exactly one sample import succeeded, mirror the server state.
      try {
        datasets.value = await api.listDatasets();
        ensureDatasetSelections();
        syncConfiguration(true);
      } catch {
        /* keep the local view if the refresh also fails */
      }
      throw error;
    } finally {
      demoLoading.value = false;
    }
  }

  function setLeftDataset(id: string): void {
    leftId.value = id;
    syncConfiguration(true);
  }

  function setRightDataset(id: string): void {
    rightId.value = id;
    syncConfiguration(true);
  }

  function setBlockingField(field: string): void {
    blockingField.value = field;
  }

  function setFilter(nextFilter: ResultFilter): void {
    filter.value = nextFilter;
  }

  function addRule(): boolean {
    const left = leftDataset.value;
    const right = rightDataset.value;
    if (!left || !right || rules.value.length >= 20) return false;

    const used = new Set(rules.value.map((rule) => rule.left));
    const leftField = left.columns.find((column) => !used.has(column));
    if (!leftField) return false;
    const rightField = right.columns.includes(leftField)
      ? leftField
      : right.columns[0];
    if (!rightField) return false;

    rules.value = [
      ...rules.value,
      {
        left: leftField,
        right: rightField,
        method: "jaro_winkler",
        weight: 0.5,
      },
    ];
    return true;
  }

  function updateRule(index: number, patch: Partial<FieldRule>): void {
    const current = rules.value[index];
    if (!current) return;
    rules.value.splice(index, 1, { ...current, ...patch });
  }

  function removeRule(index: number): void {
    if (rules.value.length <= 1) return;
    rules.value.splice(index, 1);
  }

  async function runMatch(): Promise<MatchRun> {
    const left = leftDataset.value;
    const right = rightDataset.value;
    const problem = validateConfiguration({
      left,
      right,
      blockingField: blockingField.value,
      rules: rules.value,
      highThreshold: Number(highThreshold.value),
      reviewThreshold: Number(reviewThreshold.value),
    });
    if (problem) throw new Error(problem);
    if (!left || !right) {
      throw new Error("请先导入并选择两侧数据集");
    }

    matching.value = true;
    try {
      const created = await api.createRun({
        left_dataset_id: left.id,
        right_dataset_id: right.id,
        blocking_field: blockingField.value,
        rules: rules.value.map((rule) => ({
          ...rule,
          weight: Number(rule.weight),
        })),
        high_threshold: Number(highThreshold.value),
        review_threshold: Number(reviewThreshold.value),
      });
      run.value = created;
      filter.value = "all";
      return created;
    } finally {
      matching.value = false;
    }
  }

  async function reviewResult(
    resultId: string,
    decision: ReviewDecision,
    reason: string,
  ) {
    reviewing.value = true;
    try {
      const updated = await api.reviewResult(resultId, decision, reason);
      if (run.value) {
        const index = run.value.results.findIndex(
          (result) => result.id === updated.id,
        );
        if (index >= 0) run.value.results.splice(index, 1, updated);
      }
      return updated;
    } finally {
      reviewing.value = false;
    }
  }

  return {
    datasets,
    leftId,
    rightId,
    blockingField,
    rules,
    highThreshold,
    reviewThreshold,
    run,
    filter,
    loadingDatasets,
    importing,
    demoLoading,
    matching,
    reviewing,
    demoLoaded,
    leftDataset,
    rightDataset,
    commonFields,
    isBusy,
    canRun,
    canAddRule,
    duplicateRuleFields,
    summary,
    filterCounts,
    visibleResults,
    exportUrl,
    loadDatasets,
    importDataset,
    loadDemo,
    setLeftDataset,
    setRightDataset,
    setBlockingField,
    setFilter,
    addRule,
    updateRule,
    removeRule,
    runMatch,
    reviewResult,
  };
});
