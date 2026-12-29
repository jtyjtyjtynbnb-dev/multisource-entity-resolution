import type { Dataset, FieldRule } from "../types";

const NAME_PAIRS: ReadonlyArray<readonly [string, string]> = [
  ["name", "full_name"],
  ["full_name", "name"],
  ["name", "name"],
  ["姓名", "姓名"],
  ["customer_name", "full_name"],
];

const PHONE_PAIRS: ReadonlyArray<readonly [string, string]> = [
  ["phone", "mobile"],
  ["mobile", "phone"],
  ["phone", "phone"],
  ["mobile", "mobile"],
  ["手机号", "手机号"],
];

const PREFERRED_BLOCKING_FIELDS = ["email", "id", "name"];

export function commonColumns(
  left: Dataset | null | undefined,
  right: Dataset | null | undefined,
): string[] {
  if (!left || !right) return [];
  const rightColumns = new Set(right.columns);
  return left.columns.filter((column) => rightColumns.has(column));
}

export function preferredBlockingField(
  common: string[],
  previous: string,
): string {
  if (common.includes(previous)) return previous;
  return (
    PREFERRED_BLOCKING_FIELDS.find((column) => common.includes(column)) ??
    common[0] ??
    ""
  );
}

function findPair(
  pairs: ReadonlyArray<readonly [string, string]>,
  left: Dataset,
  right: Dataset,
): readonly [string, string] | undefined {
  return pairs.find(
    ([leftField, rightField]) =>
      left.columns.includes(leftField) && right.columns.includes(rightField),
  );
}

/**
 * Build an intentionally conservative starter mapping. It avoids the blocking
 * field (which would be 1.0 for every candidate) and falls back to the first
 * shared field only when no known name/phone/email pair exists.
 */
export function buildDefaultRules(
  left: Dataset | null | undefined,
  right: Dataset | null | undefined,
  blockingField: string,
): FieldRule[] {
  if (!left || !right) return [];

  const rules: FieldRule[] = [];
  const usedLeft = new Set<string>();

  function add(
    leftField: string | undefined,
    rightField: string | undefined,
    weight: number,
    method: FieldRule["method"],
  ): void {
    if (
      !leftField ||
      !rightField ||
      usedLeft.has(leftField) ||
      leftField === blockingField ||
      !left?.columns.includes(leftField) ||
      !right?.columns.includes(rightField)
    ) {
      return;
    }
    usedLeft.add(leftField);
    rules.push({ left: leftField, right: rightField, method, weight });
  }

  const namePair = findPair(NAME_PAIRS, left, right);
  if (namePair) {
    add(namePair[0], namePair[1], 0.7, "jaro_winkler");
  }

  const phonePair = findPair(PHONE_PAIRS, left, right);
  if (phonePair && phonePair[0] !== blockingField) {
    add(phonePair[0], phonePair[1], 0.3, "exact");
  }

  if (
    left.columns.includes("email") &&
    right.columns.includes("email") &&
    blockingField !== "email"
  ) {
    add("email", "email", 0.2, "exact");
  }

  if (!rules.length) {
    const common = commonColumns(left, right);
    const preferred =
      common.find((column) => column !== blockingField) ?? common[0];
    if (preferred) {
      add(
        preferred,
        preferred,
        1,
        preferred === blockingField ? "exact" : "jaro_winkler",
      );
    }
  }

  if (rules.length === 1) {
    rules[0]!.weight = 1;
  }
  return rules;
}

export function duplicateLeftFields(rules: FieldRule[]): Set<string> {
  const counts = new Map<string, number>();
  for (const rule of rules) {
    counts.set(rule.left, (counts.get(rule.left) ?? 0) + 1);
  }
  return new Set(
    [...counts.entries()]
      .filter(([, count]) => count > 1)
      .map(([field]) => field),
  );
}

export interface ConfigurationInput {
  left: Dataset | null;
  right: Dataset | null;
  blockingField: string;
  rules: FieldRule[];
  highThreshold: number;
  reviewThreshold: number;
}

export function validateConfiguration(
  input: ConfigurationInput,
): string | null {
  const { left, right, blockingField, rules, highThreshold, reviewThreshold } =
    input;

  if (!left || !right) return "请先导入并选择两侧数据集";
  if (!blockingField) return "请选择阻塞字段";
  if (!left.columns.includes(blockingField)) {
    return `左侧数据集缺少阻塞字段「${blockingField}」`;
  }
  if (!right.columns.includes(blockingField)) {
    return `右侧数据集缺少阻塞字段「${blockingField}」`;
  }
  if (!rules.length) return "请至少配置一条字段规则";
  if (rules.length > 20) return "最多配置 20 条字段规则";

  const seen = new Set<string>();
  for (const rule of rules) {
    if (!left.columns.includes(rule.left)) {
      return `左侧数据集缺少字段「${rule.left}」`;
    }
    if (!right.columns.includes(rule.right)) {
      return `右侧数据集缺少字段「${rule.right}」`;
    }
    if (seen.has(rule.left)) {
      return `左侧字段「${rule.left}」被重复使用`;
    }
    seen.add(rule.left);
    if (!Number.isFinite(rule.weight) || rule.weight <= 0) {
      return "字段权重必须大于 0";
    }
  }

  if (
    !Number.isFinite(highThreshold) ||
    !Number.isFinite(reviewThreshold) ||
    highThreshold < 0 ||
    highThreshold > 1 ||
    reviewThreshold < 0 ||
    reviewThreshold > 1
  ) {
    return "阈值必须位于 0 到 1 之间";
  }
  if (highThreshold <= reviewThreshold) {
    return "高置信阈值必须大于复核阈值";
  }
  return null;
}
