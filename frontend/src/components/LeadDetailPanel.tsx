import { useEffect, useState, type CSSProperties } from "react";
import { Archive, ArrowUpRight, Building2, CalendarClock, Check, CircleHelp, LoaderCircle, Mail, MapPin, RotateCcw, Save, Sparkles, X } from "lucide-react";
import { LeadAIWorkspace } from "./LeadAIWorkspace";
import type { LeadDetail, LeadStatus } from "../types";

const statusNames: Record<LeadStatus, string> = {
  new: "New",
  qualified: "Qualified",
  nurturing: "Nurturing",
  disqualified: "Disqualified",
  contacted: "Contacted",
  converted: "Converted",
};

interface LeadDetailPanelProps {
  lead: LeadDetail;
  busy: boolean;
  onClose: () => void;
  onScore: () => void;
  onStatusChange: (status: LeadStatus) => void;
  onFollowupChange: (value: string | null) => void;
  onProfileUpdated: () => void;
  onArchive: () => void;
}

export function LeadDetailPanel({
  lead,
  busy,
  onClose,
  onScore,
  onStatusChange,
  onFollowupChange,
  onProfileUpdated,
  onArchive,
}: LeadDetailPanelProps) {
  const [confirmArchive, setConfirmArchive] = useState(false);
  const [followupValue, setFollowupValue] = useState("");
  const score = lead.latest_score_detail;

  useEffect(() => {
    if (!lead.next_followup_at) {
      setFollowupValue("");
      return;
    }
    const date = new Date(lead.next_followup_at);
    date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
    setFollowupValue(date.toISOString().slice(0, 16));
  }, [lead.next_followup_at]);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <div className="drawer-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <aside aria-label={`Lead details for ${lead.first_name} ${lead.last_name}`} className="detail-drawer" role="dialog">
        <div className="drawer-topbar">
          <span className="eyebrow">LEAD PROFILE</span>
          <button aria-label="Close lead details" className="icon-button" onClick={onClose}><X size={18} /></button>
        </div>
        <div className="profile-header">
          <div className="profile-avatar">{lead.first_name.charAt(0)}{lead.last_name.charAt(0)}</div>
          <div className="profile-title">
            <h2>{lead.first_name} {lead.last_name}</h2>
            <p>{lead.job_title || "Role not provided"}</p>
          </div>
          {score && <span className="profile-score">{score.score}<small>/100</small></span>}
        </div>
        <div className="drawer-section">
          <div className="section-title-row"><h3>Contact</h3><span className={`status-pill status-${lead.status}`}><span className="status-dot" />{statusNames[lead.status]}</span></div>
          <div className="detail-line"><Mail size={15} /><a href={`mailto:${lead.email}`}>{lead.email}</a></div>
          <div className="detail-line"><Building2 size={15} /><span>{lead.company?.name || "No company linked"}</span></div>
          {lead.company?.industry && <div className="detail-line"><CircleHelp size={15} /><span>{lead.company.industry}</span></div>}
          {lead.company?.country && <div className="detail-line"><MapPin size={15} /><span>{lead.company.country}</span></div>}
          <label className="status-select-label" htmlFor="lead-status">Update status</label>
          <select id="lead-status" onChange={(event) => onStatusChange(event.target.value as LeadStatus)} value={lead.status}>
            {Object.entries(statusNames).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
          <label className="status-select-label" htmlFor="lead-followup">Next follow-up</label>
          <div className="followup-editor">
            <CalendarClock size={15} />
            <input
              id="lead-followup"
              onChange={(event) => setFollowupValue(event.target.value)}
              type="datetime-local"
              value={followupValue}
            />
            <button
              aria-label="Save follow-up"
              className="icon-button followup-save"
              disabled={busy}
              onClick={() => onFollowupChange(followupValue ? new Date(followupValue).toISOString() : null)}
              type="button"
            >
              <Save size={15} />
            </button>
          </div>
        </div>

        <div className="drawer-section score-section">
          <div className="section-title-row">
            <div><h3>Lead score</h3><p className="section-caption">Transparent ICP fit, not a conversion prediction</p></div>
            <button className="button button-outline button-small" disabled={busy} onClick={onScore}>
              {busy ? <LoaderCircle className="spin" size={14} /> : <Sparkles size={14} />}
              {score ? "Re-score" : "Score lead"}
            </button>
          </div>
          {score ? (
            <div className="score-explanation">
              <div className="score-summary">
                <div className="score-ring" style={{ "--score": `${score.score}%` } as CSSProperties}>
                  <strong>{score.score}</strong><span>FIT SCORE</span>
                </div>
                <div>
                  <span className={`category-tag category-${score.category}`}>{score.category.replaceAll("_", " ")}</span>
                  <p className="recommendation">{score.recommended_action}</p>
                </div>
              </div>
              {score.factor_breakdown.map((factor) => (
                <div className="factor-row" key={factor.factor}>
                  <div className="factor-meta"><span>{factor.factor.replaceAll("_", " ")}</span><strong>{factor.points}<small>/{factor.max_points}</small></strong></div>
                  <div className="factor-track"><span style={{ width: `${factor.max_points ? (factor.points / factor.max_points) * 100 : 0}%` }} /></div>
                  <p>{factor.explanation}</p>
                </div>
              ))}
              {score.missing_fields.length > 0 && (
                <div className="missing-fields"><strong>Missing information</strong><span>{score.missing_fields.join(", ")}</span></div>
              )}
              <p className="methodology-note">{score.methodology_note}</p>
            </div>
          ) : (
            <div className="score-empty">
              <div className="empty-icon"><Sparkles size={17} /></div>
              <strong>Not scored yet</strong>
              <p>Run the explainable scoring rules to see fit factors and a recommended next step.</p>
            </div>
          )}
        </div>

        <div className="drawer-section ai-section">
          <div className="section-title-row"><div><h3>AI workbench</h3><p className="section-caption">Research context and prepare a reviewable draft</p></div></div>
          <LeadAIWorkspace lead={lead} onProfileUpdated={onProfileUpdated} />
        </div>

        <div className="drawer-section drawer-meta">
          <h3>Record details</h3>
          <div className="meta-row"><span>Source</span><strong>{lead.source}</strong></div>
          <div className="meta-row"><span>Added</span><strong>{new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(lead.created_at))}</strong></div>
          <div className="meta-row"><span>Research reports</span><strong>{lead.research_count}</strong></div>
          <div className="meta-row"><span>Outreach drafts</span><strong>{lead.outreach_count}</strong></div>
        </div>
        <div className="drawer-footer">
          {confirmArchive ? (
            <div className="archive-confirm">
              <span>{lead.is_archived ? "Restore this lead?" : "Archive this lead?"}</span>
              <button className={`button ${lead.is_archived ? "button-primary" : "button-danger"} button-small`} disabled={busy} onClick={onArchive}>
                Yes, {lead.is_archived ? "restore" : "archive"}
              </button>
              <button className="button button-quiet button-small" onClick={() => setConfirmArchive(false)}>Cancel</button>
            </div>
          ) : (
            <button className="button button-quiet archive-button" disabled={busy} onClick={() => setConfirmArchive(true)}>
              {lead.is_archived ? <RotateCcw size={15} /> : <Archive size={15} />}
              {lead.is_archived ? "Restore lead" : "Archive lead"}
              {lead.is_archived && <ArrowUpRight className="subtle-icon" size={13} />}
            </button>
          )}
          {busy && <span className="drawer-saving"><LoaderCircle className="spin" size={14} /> Saving</span>}
          {!busy && <span className="drawer-saved"><Check size={14} /> Synced</span>}
        </div>
      </aside>
    </div>
  );
}
