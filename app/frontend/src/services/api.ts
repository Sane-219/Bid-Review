// API 客户端：fetch 封装 + 全部契约端点（T016，contracts/rest-api.md）。
import type {
  ChecklistBundle,
  ClauseOut,
  DegradationStatus,
  DocumentKind,
  DocumentOut,
  FlowGraph,
  MatchResult,
  PageOut,
  Project,
  QualificationOut,
  ReferencesBundle,
  ReportFormat,
  ReportOut,
  TaskOut,
  TriggerOut,
  UploadResponse,
} from "../types/api";

const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public hint?: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, init);
  if (!resp.ok) {
    let message = resp.statusText;
    let hint: string | undefined;
    try {
      const body = (await resp.json()) as {
        error?: { message?: string; hint?: string };
        detail?: unknown;
      };
      if (body.error?.message) {
        message = body.error.message;
        hint = body.error.hint;
      } else if (typeof body.detail === "string") {
        message = body.detail;
      } else if (Array.isArray(body.detail) && body.detail.length > 0) {
        message = String((body.detail[0] as { msg?: string }).msg ?? message);
      }
    } catch {
      // 非 JSON 错误体：保留 statusText
    }
    throw new ApiError(resp.status, message, hint);
  }
  if (resp.status === 204) {
    return undefined as T;
  }
  return (await resp.json()) as T;
}

function json<T>(path: string, body: unknown, method = "POST"): Promise<T> {
  return request<T>(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const api = {
  // health
  degradation: () => request<DegradationStatus>("/health/degradation"),

  // projects
  listProjects: () => request<Project[]>("/projects"),
  createProject: (name: string) => json<Project>("/projects", { name }),
  getProject: (id: string) => request<Project>(`/projects/${id}`),
  deleteProject: (id: string) =>
    request<undefined>(`/projects/${id}`, { method: "DELETE" }),

  // documents
  uploadDocument: async (
    projectId: string,
    kind: DocumentKind,
    file: File,
  ): Promise<UploadResponse> => {
    const form = new FormData();
    form.append("file", file);
    return request<UploadResponse>(
      `/projects/${projectId}/documents?kind=${encodeURIComponent(kind)}`,
      { method: "POST", body: form },
    );
  },
  getDocument: (documentId: string) => request<DocumentOut>(`/documents/${documentId}`),
  getPages: (documentId: string) => request<PageOut[]>(`/documents/${documentId}/pages`),
  retryDocument: (documentId: string) =>
    request<UploadResponse>(`/documents/${documentId}/retry`, { method: "POST" }),
  getTasks: (projectId: string) => request<TaskOut[]>(`/projects/${projectId}/tasks`),

  // clauses
  getClauses: (projectId: string, category?: string) =>
    request<ClauseOut[]>(
      `/projects/${projectId}/clauses${category ? `?category=${category}` : ""}`,
    ),
  triggerExtract: (projectId: string) =>
    request<TriggerOut>(`/projects/${projectId}/extract`, { method: "POST" }),
  getClause: (clauseId: string) => request<ClauseOut>(`/clauses/${clauseId}`),

  // matching
  getQualifications: (projectId: string) =>
    request<QualificationOut[]>(`/projects/${projectId}/qualifications`),
  triggerMatch: (projectId: string) =>
    request<TriggerOut>(`/projects/${projectId}/match`, { method: "POST" }),
  getChecklist: (projectId: string, sinceVersion = 0) =>
    request<ChecklistBundle | null>(
      `/projects/${projectId}/checklist?since_version=${sinceVersion}`,
    ),
  overrideConclusion: (conclusionId: string, result: MatchResult) =>
    request<import("../types/api").ConclusionOut>(`/conclusions/${conclusionId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ result }),
    }),

  // flow
  getFlow: (projectId: string) => request<FlowGraph>(`/projects/${projectId}/flow`),

  // reports
  createReport: (projectId: string, format: ReportFormat) =>
    json<ReportOut>(`/projects/${projectId}/reports`, { format }),
  listReports: (projectId: string) => request<ReportOut[]>(`/projects/${projectId}/reports`),
  reportDownloadUrl: (reportId: string) => `${BASE}/reports/${reportId}/download`,

  // references
  getReferences: (conclusionId: string, limit = 5) =>
    request<ReferencesBundle>(`/conclusions/${conclusionId}/references?limit=${limit}`),
};
