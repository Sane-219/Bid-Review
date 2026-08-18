// 前端契约类型：与后端 Pydantic schemas 对齐（contracts/rest-api.md，T016）。

export type DocumentKind = "tender" | "qualification" | "historical";
export type ClauseCategory = "qualification" | "scoring" | "disqualification" | "timeline";
export type MatchResult = "satisfied" | "missing" | "at_risk";
export type ReportFormat = "docx" | "pdf" | "xlsx";

export interface Project {
  id: string;
  name: string;
  bid_deadline: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface DocumentOut {
  id: string;
  project_id: string;
  kind: DocumentKind;
  file_name: string;
  mime: string;
  size_bytes: number;
  sha256: string;
  status: string; // uploaded/queued/parsing/parsed/failed
  needs_review_pages: number;
  error_message: string | null;
  created_at: string;
}

export interface PageOut {
  id: string;
  page_no: number;
  text: string;
  confidence: number;
  needs_review: boolean;
}

export interface UploadResponse {
  document_id: string;
  task_id: string;
}

export interface TaskOut {
  id: string;
  type: string; // ocr/extract/match/embed/export
  document_id: string | null;
  status: string; // queued/running/succeeded/failed
  progress: number;
  last_error: string | null;
}

export interface ClauseOut {
  id: string;
  project_id: string;
  document_id: string;
  category: ClauseCategory;
  content: string;
  excerpt: string;
  page_no: number;
  source: string; // rules/llm
  confidence: number;
  created_at: string;
}

export interface TriggerOut {
  task_id: string;
  status: string;
}

export interface QualificationOut {
  id: string;
  project_id: string;
  document_id: string;
  name: string;
  issuer: string | null;
  valid_from: string | null;
  valid_until: string | null;
  evidence_excerpt: string;
  evidence_page: number;
}

export interface ChecklistOut {
  id: string;
  project_id: string;
  version: number;
  degraded: boolean;
  degraded_note: string | null;
  generated_at: string;
}

export interface ConclusionOut {
  id: string;
  checklist_id: string;
  project_id: string;
  clause_id: string;
  qualification_id: string | null;
  result: MatchResult;
  reason: string;
  requirement_excerpt: string;
  evidence_excerpt: string | null;
  needs_human_review: boolean;
  human_override: MatchResult | null;
}

export interface ChecklistBundle {
  checklist: ChecklistOut;
  conclusions: ConclusionOut[];
}

export interface FlowNode {
  id: string;
  label: string;
  date: string | null;
  is_deadline: boolean;
  clause_id: string | null;
  alert: boolean;
  alert_message: string | null;
}

export interface FlowEdge {
  id: string;
  source: string;
  target: string;
}

export interface FlowGraph {
  nodes: FlowNode[];
  edges: FlowEdge[];
  alert_days: number;
}

export interface ReportOut {
  id: string;
  project_id: string;
  format: ReportFormat;
  status: string; // queued/running/ready/failed
  content_hash: string | null;
  error_message: string | null;
}

export interface HistoricalReference {
  chunk_id: string;
  document_id: string;
  text: string;
  score: number;
}

export interface ReferencesBundle {
  suggestion: string;
  references: HistoricalReference[];
}

export interface DegradationStatus {
  gateway_available: boolean;
  notice: string | null;
}
