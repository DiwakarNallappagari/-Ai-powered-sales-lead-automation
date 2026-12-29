export type LeadStatus =
  | "new"
  | "qualified"
  | "nurturing"
  | "disqualified"
  | "contacted"
  | "converted";

export interface CompanySummary {
  id: string;
  name: string;
  normalized_domain: string | null;
  industry: string | null;
  employee_range: string | null;
  country: string | null;
}

export interface LeadScore {
  id: string;
  score: number;
  category: string;
  ruleset_version: string;
  recommended_action: string;
  created_at: string;
}

export interface ScoreDetail extends LeadScore {
  factor_breakdown: Array<{
    factor: string;
    points: number;
    max_points: number;
    matched_value?: string | null;
    explanation: string;
  }>;
  missing_fields: string[];
  methodology_note: string;
}

export interface Lead {
  id: string;
  company_id: string | null;
  email: string;
  normalized_email: string;
  first_name: string;
  last_name: string;
  job_title: string | null;
  phone: string | null;
  source: string;
  status: LeadStatus;
  is_archived: boolean;
  last_contacted_at: string | null;
  next_followup_at: string | null;
  created_at: string;
  updated_at: string;
  company: CompanySummary | null;
  latest_score: LeadScore | null;
}

export interface LeadDetail extends Lead {
  latest_score_detail: ScoreDetail | null;
  research_count: number;
  outreach_count: number;
}

export interface PipelineCount {
  status: LeadStatus;
  count: number;
}

export interface ActivityItem {
  id: string;
  action: string;
  summary: string;
  occurred_at: string;
}

export interface AnalyticsOverview {
  total_leads: number;
  qualified_leads: number;
  hot_leads: number;
  due_followups: number;
  scored_leads: number;
  average_score: number | null;
  pipeline: PipelineCount[];
  recent_activity: ActivityItem[];
}

export interface ResearchReport {
  id: string;
  company_id: string;
  lead_id: string | null;
  provider: string;
  model_name: string;
  status: "completed" | "fallback" | "failed" | string;
  summary: string;
  business_needs: string[];
  product_opportunities: string[];
  evidence_notes: string[];
  uncertainties: string[];
  industry: string | null;
  business_model: string | null;
  employee_range: string | null;
  products_services: string[];
  potential_customer_fit: string;
  confidence_score: number;
  sources: Array<{ title: string; url: string; cited_text: string | null }>;
  unknown_fields: string[];
  created_at: string;
}

export interface OutreachDraft {
  id: string;
  lead_id: string;
  subject: string;
  body: string;
  tone: string;
  status: "draft" | "approved" | "archived" | string;
  model_name: string;
  context_used: Record<string, unknown>;
  approved_at: string | null;
  created_at: string;
}

export interface WorkflowExecution {
  id: string;
  workflow_name: string;
  trigger_type: string;
  status: "pending" | "running" | "succeeded" | "failed" | "skipped" | string;
  attempt_count: number;
  max_attempts: number;
  error_message: string | null;
  payload_summary: Record<string, unknown>;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  created_at: string;
}

export interface AuditHistoryItem {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  changes: Record<string, unknown>;
  request_id: string | null;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ImportSummary {
  workflow_execution_id: string;
  filename: string;
  total_rows: number;
  imported_count: number;
  duplicate_count: number;
  error_count: number;
  imported_lead_ids: string[];
  enrichment_execution_ids: string[];
  enrichment_skipped_count: number;
  enrichment_skipped_reason: string | null;
  errors: Array<{
    row_number: number;
    email: string | null;
    code: string;
    reason: string;
  }>;
}

export interface HealthStatus {
  status: string;
  database: {
    connected: boolean;
    status: string;
  };
}

export interface CreateLeadInput {
  first_name: string;
  last_name: string;
  email: string;
  job_title: string;
  source: string;
  status: LeadStatus;
  next_followup_at: string | null;
  company_name: string;
  company_domain: string;
  company_industry: string;
  company_employee_range: string;
  company_country: string;
}
