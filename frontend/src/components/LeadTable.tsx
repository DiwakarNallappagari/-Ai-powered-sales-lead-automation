import { ArrowDownRight, ArrowUpRight, ArrowUpRightFromSquare, Building2 } from "lucide-react";
import type { Lead, LeadStatus } from "../types";

const statusNames: Record<LeadStatus, string> = {
  new: "New",
  qualified: "Qualified",
  nurturing: "Nurturing",
  disqualified: "Disqualified",
  contacted: "Contacted",
  converted: "Converted",
};

function initials(lead: Lead): string {
  return `${lead.first_name.charAt(0)}${lead.last_name.charAt(0)}`.toUpperCase();
}

function scoreTone(score: number): string {
  if (score >= 80) return "score-high";
  if (score >= 60) return "score-mid";
  return "score-low";
}

interface LeadTableProps {
  leads: Lead[];
  onSelect: (lead: Lead) => void;
}

export function LeadTable({ leads, onSelect }: LeadTableProps) {
  if (leads.length === 0) {
    return (
      <div className="empty-table">
        <div className="empty-icon">
          <Building2 size={21} />
        </div>
        <h3>No matching leads</h3>
        <p>Try adjusting your search or filters, or add a new lead.</p>
      </div>
    );
  }

  return (
    <div className="table-scroll">
      <table className="lead-table">
        <thead>
          <tr>
            <th>Contact</th>
            <th>Company</th>
            <th>Status</th>
            <th>Lead score</th>
            <th>Added</th>
            <th aria-label="Open lead" />
          </tr>
        </thead>
        <tbody>
          {leads.map((lead) => {
            const score = lead.latest_score?.score;
            return (
              <tr
                className="lead-row"
                key={lead.id}
                onClick={() => onSelect(lead)}
                tabIndex={0}
                onKeyDown={(event) => {
                  if (event.key === "Enter") onSelect(lead);
                }}
              >
                <td>
                  <div className="contact-cell">
                    <span className="avatar">{initials(lead)}</span>
                    <span className="contact-copy">
                      <strong>{lead.first_name} {lead.last_name}</strong>
                      <span>{lead.email}</span>
                    </span>
                  </div>
                </td>
                <td>
                  <div className="company-cell">
                    <strong>{lead.company?.name || "—"}</strong>
                    <span>{lead.job_title || "Role not provided"}</span>
                  </div>
                </td>
                <td>
                  <span className={`status-pill status-${lead.status}`}>
                    <span className="status-dot" />
                    {statusNames[lead.status] || lead.status}
                  </span>
                  {lead.is_archived && <span className="archived-badge">Archived</span>}
                </td>
                <td>
                  {score === undefined ? (
                    <span className="score-unset">Not scored</span>
                  ) : (
                    <span className={`score-pill ${scoreTone(score)}`}>
                      {score >= 60 ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
                      {score}
                    </span>
                  )}
                </td>
                <td className="date-cell">
                  {new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(
                    new Date(lead.created_at),
                  )}
                </td>
                <td className="open-cell">
                  <ArrowUpRightFromSquare size={15} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
