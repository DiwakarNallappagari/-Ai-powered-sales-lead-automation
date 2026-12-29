import { useEffect, useRef, useState } from "react";
import { AlertCircle, Check, FileText, LoaderCircle, RefreshCw, Sparkles } from "lucide-react";
import {
  generateOutreach,
  getWorkflow,
  getOutreachDrafts,
  getResearch,
  queueCompanyEnrichment,
  researchCompany,
  updateOutreachDraft,
} from "../api";
import type { LeadDetail, OutreachDraft, ResearchReport, WorkflowExecution } from "../types";

export function LeadAIWorkspace({
  lead,
  onProfileUpdated,
}: {
  lead: LeadDetail;
  onProfileUpdated: () => void;
}) {
  const [research, setResearch] = useState<ResearchReport | null>(null);
  const [draft, setDraft] = useState<OutreachDraft | null>(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<"research" | "draft" | "save" | "approve" | "enrich" | null>(null);
  const [enrichmentRun, setEnrichmentRun] = useState<WorkflowExecution | null>(null);
  const [error, setError] = useState("");
  const profileUpdated = useRef(onProfileUpdated);

  useEffect(() => {
    profileUpdated.current = onProfileUpdated;
  }, [onProfileUpdated]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    Promise.all([getResearch(lead.id), getOutreachDrafts(lead.id)])
      .then(([reports, drafts]) => {
        if (!active) return;
        setResearch(reports[0] ?? null);
        setDraft(drafts[0] ?? null);
        setSubject(drafts[0]?.subject ?? "");
        setBody(drafts[0]?.body ?? "");
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Could not load AI work.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [lead.id]);

  useEffect(() => {
    if (!enrichmentRun || !["pending", "running"].includes(enrichmentRun.status)) return;
    let active = true;
    let notified = false;
    const timer = window.setInterval(() => {
      void getWorkflow(enrichmentRun.id)
        .then((run) => {
          if (!active) return;
          setEnrichmentRun(run);
          if (run.status === "succeeded" && !notified) {
            notified = true;
            profileUpdated.current();
          }
        })
        .catch((caught: unknown) => {
          if (active) setError(caught instanceof Error ? caught.message : "Could not check enrichment status.");
        });
    }, 1500);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [enrichmentRun?.id, enrichmentRun?.status]);

  async function runResearch() {
    setBusy("research");
    setError("");
    try {
      setResearch(await researchCompany(lead.id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Company research failed.");
    } finally {
      setBusy(null);
    }
  }

  async function createDraft() {
    setBusy("draft");
    setError("");
    try {
      const next = await generateOutreach(lead.id);
      setDraft(next);
      setSubject(next.subject);
      setBody(next.body);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Draft generation failed.");
    } finally {
      setBusy(null);
    }
  }

  async function enrichProfile() {
    if (!lead.company) return;
    setBusy("enrich");
    setError("");
    try {
      setEnrichmentRun(await queueCompanyEnrichment(lead.company.id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not queue company enrichment.");
    } finally {
      setBusy(null);
    }
  }

  async function saveDraft(status?: "approved") {
    if (!draft) return;
    setBusy(status ? "approve" : "save");
    setError("");
    try {
      const updated = await updateOutreachDraft(draft.id, {
        subject,
        body,
        ...(status ? { status } : {}),
      });
      setDraft(updated);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save this draft.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="ai-workspace">
      {error && <div className="ai-error" role="alert"><AlertCircle size={14} />{error}</div>}
      <section className="ai-card">
        <div className="ai-card-heading">
          <div className="ai-title-icon"><Sparkles size={15} /></div>
          <div><h3>Company research</h3><span>{research ? new Date(research.created_at).toLocaleString() : "Generated from saved profile"}</span></div>
          <button className="button button-outline button-small" disabled={busy !== null || loading || !lead.company} onClick={() => void runResearch()}>
            {busy === "research" ? <LoaderCircle className="spin" size={13} /> : research ? <RefreshCw size={13} /> : <Sparkles size={13} />}
            {research ? "Refresh" : "Research"}
          </button>
          <button className="button button-outline button-small" disabled={busy !== null || loading || !lead.company} onClick={() => void enrichProfile()}>
            {busy === "enrich" ? <LoaderCircle className="spin" size={13} /> : <RefreshCw size={13} />}
            Enrich
          </button>
        </div>
        {enrichmentRun && <span className={`enrichment-state enrichment-${enrichmentRun.status}`}>
          Enrichment {enrichmentRun.status}
          {enrichmentRun.error_message ? ` · ${enrichmentRun.error_message}` : ""}
        </span>}
        {!lead.company ? (
          <p className="ai-empty-copy">Add company details to this lead to create a research brief.</p>
        ) : loading ? (
          <p className="ai-empty-copy"><LoaderCircle className="spin" size={13} /> Loading saved research…</p>
        ) : research ? (
          <div className="ai-report">
            {research.status === "fallback" && <span className="ai-fallback-badge">Local fallback · Claude not configured</span>}
            <div className="ai-research-facts">
              <span><strong>Industry</strong>{research.industry || "Unknown"}</span>
              <span><strong>Business model</strong>{research.business_model || "Unknown"}</span>
              <span><strong>Employee range</strong>{research.employee_range || "Unknown"}</span>
              <span><strong>Evidence confidence</strong>{research.confidence_score}%</span>
            </div>
            <p>{research.summary}</p>
            {research.products_services.length > 0 && <div><strong>Products and services</strong><ul>{research.products_services.map((item) => <li key={item}>{item}</li>)}</ul></div>}
            {research.potential_customer_fit && <div><strong>Potential customer fit</strong><p>{research.potential_customer_fit}</p></div>}
            {research.business_needs.length > 0 && <div><strong>Potential needs</strong><ul>{research.business_needs.map((item) => <li key={item}>{item}</li>)}</ul></div>}
            {research.product_opportunities.length > 0 && <div><strong>Possible opportunities</strong><ul>{research.product_opportunities.map((item) => <li key={item}>{item}</li>)}</ul></div>}
            {research.evidence_notes.length > 0 && <div><strong>Provided evidence</strong><ul>{research.evidence_notes.map((item) => <li key={item}>{item}</li>)}</ul></div>}
            {research.uncertainties.length > 0 && <div className="ai-uncertainty"><strong>Verify before outreach</strong><ul>{research.uncertainties.map((item) => <li key={item}>{item}</li>)}</ul></div>}
            {research.unknown_fields.length > 0 && <div className="ai-uncertainty"><strong>Unknown fields</strong><ul>{research.unknown_fields.map((item) => <li key={item}>{item}</li>)}</ul></div>}
            {research.sources.length > 0 && <div className="ai-sources"><strong>Research sources</strong>{research.sources.map((source) => (
              <a href={source.url} key={`${source.url}-${source.title}`} rel="noreferrer" target="_blank">
                {source.title}<span>{source.url}</span>
              </a>
            ))}</div>}
          </div>
        ) : <p className="ai-empty-copy">No research report yet. Nothing is searched or assumed until you request a brief.</p>}
      </section>

      <section className="ai-card">
        <div className="ai-card-heading">
          <div className="ai-title-icon draft-icon"><FileText size={15} /></div>
          <div><h3>Outreach draft</h3><span>{draft ? `${draft.status} · ${draft.model_name}` : "Human review required"}</span></div>
          <button className="button button-outline button-small" disabled={busy !== null || loading} onClick={() => void createDraft()}>
            {busy === "draft" ? <LoaderCircle className="spin" size={13} /> : <Sparkles size={13} />}
            {draft ? "Generate new" : "Generate"}
          </button>
        </div>
        {loading ? <p className="ai-empty-copy"><LoaderCircle className="spin" size={13} /> Loading saved drafts…</p> : draft ? (
          <div className="draft-editor">
            {draft.context_used.generation_status === "fallback" && <span className="ai-fallback-badge">Template fallback · edit before use</span>}
            <label>Subject<input maxLength={255} onChange={(event) => setSubject(event.target.value)} value={subject} /></label>
            <label>Email body<textarea maxLength={10000} onChange={(event) => setBody(event.target.value)} rows={7} value={body} /></label>
            <div className="draft-actions">
              <button className="button button-outline button-small" disabled={busy !== null} onClick={() => void saveDraft()}>
                {busy === "save" ? <LoaderCircle className="spin" size={13} /> : <Check size={13} />}Save edits
              </button>
              <button className="button button-primary button-small" disabled={busy !== null || draft.status === "approved"} onClick={() => void saveDraft("approved")}>
                {busy === "approve" ? <LoaderCircle className="spin" size={13} /> : <Check size={13} />}
                {draft.status === "approved" ? "Approved" : "Approve draft"}
              </button>
            </div>
            <p className="draft-safety-note">Approval records your review only. The system never sends emails.</p>
          </div>
        ) : <p className="ai-empty-copy">Create an editable first-touch email from the lead profile. No message is sent.</p>}
      </section>
    </div>
  );
}
