import type {
  ApiErrorPayload,
  Dataset,
  HealthStatus,
  MatchResult,
  MatchRun,
  ReviewDecision,
  RunPayload,
} from "../types";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function describeError(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "操作失败，请稍后重试";
}

function extractDetail(payload: unknown): string {
  if (!payload || typeof payload !== "object") return "";
  const detail = (payload as ApiErrorPayload).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => String(item?.msg ?? "").replace(/^Value error,\s*/i, ""))
      .filter(Boolean)
      .join("；");
  }
  return "";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(0, "无法连接后端服务，请确认服务已启动");
  }

  const contentType = response.headers.get("content-type") ?? "";
  let payload: unknown = null;
  if (contentType.includes("application/json")) {
    payload = await response.json().catch(() => null);
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      extractDetail(payload) || `请求失败（HTTP ${response.status}）`,
    );
  }
  return payload as T;
}

export const api = {
  health(): Promise<HealthStatus> {
    return request<HealthStatus>("/api/health");
  },

  listDatasets(): Promise<Dataset[]> {
    return request<Dataset[]>("/api/datasets");
  },

  importDataset(name: string, file: File): Promise<Dataset> {
    const form = new FormData();
    form.append("name", name);
    form.append("file", file);
    return request<Dataset>("/api/datasets/import", {
      method: "POST",
      body: form,
    });
  },

  createRun(payload: RunPayload): Promise<MatchRun> {
    return request<MatchRun>("/api/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  reviewResult(
    resultId: string,
    decision: ReviewDecision,
    reason: string,
  ): Promise<MatchResult> {
    return request<MatchResult>(
      `/api/results/${encodeURIComponent(resultId)}/review`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, reason }),
      },
    );
  },

  exportUrl(runId: string): string {
    return `/api/runs/${encodeURIComponent(runId)}/export`;
  },
};

export async function loadSampleText(filename: string): Promise<string> {
  const response = await fetch(`/samples/${encodeURIComponent(filename)}`);
  if (!response.ok) {
    throw new ApiError(
      response.status,
      `示例文件加载失败（HTTP ${response.status}）`,
    );
  }
  return response.text();
}
