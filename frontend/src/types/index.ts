export type MatchingMethod = "exact" | "jaro_winkler";

export type Band = "high" | "review" | "low";

export type ReviewStatus = "pending" | "confirmed" | "rejected";

export type ReviewDecision = "confirm" | "reject";

export type ResultFilter = "all" | Band | "reviewed";

export interface DatasetQuality {
  missing: Record<string, number>;
  missing_cells: number;
  cell_count: number;
  duplicate_rows: number;
}

export interface Dataset {
  id: string;
  name: string;
  filename: string | null;
  row_count: number;
  column_count: number;
  columns: string[];
  quality: DatasetQuality;
  preview: Record<string, unknown>[];
  created_at: string;
}

export interface DatasetRef {
  id: string;
  name: string;
  row_count: number;
}

export interface FieldRule {
  left: string;
  right: string;
  method: MatchingMethod;
  weight: number;
}

export interface RunThresholds {
  high: number;
  review: number;
}

export interface RunPayload {
  left_dataset_id: string;
  right_dataset_id: string;
  blocking_field: string;
  rules: FieldRule[];
  high_threshold: number;
  review_threshold: number;
}

export interface FieldEvidence {
  similarity: number;
  matched: boolean;
  method: MatchingMethod;
  weight: number;
  contribution: number;
  left_value: string;
  right_value: string;
  right_field: string;
}

export interface AuditEntry {
  decision: ReviewDecision;
  reason: string;
  at: string;
}

export interface MatchResult {
  id: string;
  run_id: string;
  left_id: string;
  right_id: string;
  left_row: number;
  right_row: number;
  blocking_key: string;
  score: number;
  band: Band;
  review_status: ReviewStatus;
  evidence: Record<string, FieldEvidence>;
  audit: AuditEntry[];
}

export interface MatchRun {
  id: string;
  created_at: string;
  status: string;
  left_dataset: DatasetRef;
  right_dataset: DatasetRef;
  blocking_field: string;
  rules: FieldRule[];
  thresholds: RunThresholds;
  result_count: number;
  band_counts: Record<Band, number>;
  results: MatchResult[];
}

export interface HealthStatus {
  status: string;
  version: string;
  storage: string;
  max_candidate_pairs: number;
}

export interface ApiErrorPayload {
  detail?: string | Array<{ msg?: string }>;
}
