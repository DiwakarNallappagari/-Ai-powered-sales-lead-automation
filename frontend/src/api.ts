import type {
  CreateLeadInput,
  AnalyticsOverview,
  AuditHistoryItem,
  HealthStatus,
  ImportSummary,
  Lead,
  LeadDetail,
  LeadStatus,
  OutreachDraft,
  PaginatedResponse,
  ResearchReport,
  ScoreDetail,
  WorkflowExecution,
} from "./types";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  const body: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const data = body as {
      error?: { message?: string };
      detail?: string | Array<{ msg?: string }>;
    } | null;
    const detail = Array.isArray(data?.detail)
      ? data.detail.map((item) => item.msg).filter(Boolean).join("; ")
      : data?.detail;
    throw new Error(data?.error?.message || detail || `Request failed (${response.status})`);
  }

  return body as T;
}

export function getLeads(options: {
  page?: number;
  pageSize?: number;
  search?: string;
  status?: LeadStatus | "";
  includeArchived?: boolean;
} = {}): Promise<PaginatedResponse<Lead>> {
  const params = new URLSearchParams({
    page: String(options.page ?? 1),
    page_size: String(options.pageSize ?? 100),
    sort_by: "created_at",
    sort_dir: "desc",
  });
  if (options.search) params.set("search", options.search);
  if (options.status) params.set("status", options.status);
  if (options.includeArchived) params.set("include_archived", "true");
  return request(`/leads?${params.toString()}`);
}

export function getLead(id: string): Promise<LeadDetail> {
  return request(`/leads/${id}`);
}

export function createLead(payload: CreateLeadInput): Promise<Lead> {
  return request("/leads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function updateLeadStatus(id: string, status: LeadStatus): Promise<Lead> {
  return updateLead(id, { status });
}

export function updateLead(
  id: string,
  payload: { status?: LeadStatus; next_followup_at?: string | null },
): Promise<Lead> {
  return request(`/leads/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function archiveLead(id: string): Promise<Lead> {
  return request(`/leads/${id}/archive`, { method: "POST" });
}

export function restoreLead(id: string): Promise<Lead> {
  return request(`/leads/${id}/restore`, { method: "POST" });
}

export function scoreLead(id: string): Promise<ScoreDetail> {
  return request(`/leads/${id}/score`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
}

export function scoreLeads(ids: string[]): Promise<{ scored_count: number }> {
  return request("/leads/score-batch", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ lead_ids: ids }),
  });
}

export function importLeads(file: File): Promise<ImportSummary> {
  const form = new FormData();
  form.append("file", file);
  return request("/leads/import", { method: "POST", body: form });
}

export function getHealth(): Promise<HealthStatus> {
  return fetch("/health").then(async (response) => {
    if (!response.ok) throw new Error("Backend health check failed");
    return response.json() as Promise<HealthStatus>;
  });
}

export function getAnalytics(): Promise<AnalyticsOverview> {
  return request("/analytics/overview");
}

export function getAuditHistory(options: {
  page?: number;
  pageSize?: number;
} = {}): Promise<PaginatedResponse<AuditHistoryItem>> {
  const params = new URLSearchParams({
    page: String(options.page ?? 1),
    page_size: String(options.pageSize ?? 20),
  });
  return request(`/analytics/activity?${params.toString()}`);
}

export function getWorkflows(options: {
  page?: number;
  pageSize?: number;
  status?: string;
} = {}): Promise<PaginatedResponse<WorkflowExecution>> {
  const params = new URLSearchParams({
    page: String(options.page ?? 1),
    page_size: String(options.pageSize ?? 20),
  });
  if (options.status) params.set("status", options.status);
  return request(`/workflows?${params.toString()}`);
}

export function retryWorkflow(id: string): Promise<WorkflowExecution> {
  return request(`/workflows/${id}/retry`, { method: "POST" });
}

export function getWorkflow(id: string): Promise<WorkflowExecution> {
  return request(`/workflows/${id}`);
}

export function queueCompanyEnrichment(companyId: string): Promise<WorkflowExecution> {
  return request(`/companies/${companyId}/enrich`, { method: "POST" });
}

export function getResearch(leadId: string): Promise<ResearchReport[]> {
  return request(`/leads/${leadId}/research`);
}

export function researchCompany(leadId: string): Promise<ResearchReport> {
  return request(`/leads/${leadId}/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
}

export function getOutreachDrafts(leadId: string): Promise<OutreachDraft[]> {
  return request(`/leads/${leadId}/outreach`);
}

export function generateOutreach(leadId: string): Promise<OutreachDraft> {
  return request(`/leads/${leadId}/generate-outreach`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ tone: "consultative" }),
  });
}

export function updateOutreachDraft(
  draftId: string,
  payload: { subject?: string; body?: string; status?: string },
): Promise<OutreachDraft> {
  return request(`/outreach-drafts/${draftId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
