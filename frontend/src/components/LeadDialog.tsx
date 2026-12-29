import { useState, type FormEvent } from "react";
import { Building2, X } from "lucide-react";
import type { CreateLeadInput } from "../types";

const emptyLead: CreateLeadInput = {
  first_name: "",
  last_name: "",
  email: "",
  job_title: "",
  source: "manual",
  status: "new",
  next_followup_at: null,
  company_name: "",
  company_domain: "",
  company_industry: "",
  company_employee_range: "",
  company_country: "",
};

interface LeadDialogProps {
  onClose: () => void;
  onSubmit: (lead: CreateLeadInput) => Promise<void>;
}

export function LeadDialog({ onClose, onSubmit }: LeadDialogProps) {
  const [form, setForm] = useState<CreateLeadInput>(emptyLead);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function setField<K extends keyof CreateLeadInput>(field: K, value: CreateLeadInput[K]) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await onSubmit({
        ...form,
        next_followup_at: form.next_followup_at
          ? new Date(form.next_followup_at).toISOString()
          : null,
      });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not create this lead.");
      setSaving(false);
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section aria-labelledby="create-lead-title" aria-modal="true" className="modal-card" role="dialog">
        <div className="modal-heading">
          <div className="modal-icon"><Building2 size={19} /></div>
          <div>
            <h2 id="create-lead-title">Add a lead</h2>
            <p>Create a contact and optionally associate their company.</p>
          </div>
          <button aria-label="Close dialog" className="icon-button" onClick={onClose} type="button"><X size={18} /></button>
        </div>
        <form className="lead-form" onSubmit={handleSubmit}>
          <div className="form-section-label">CONTACT DETAILS</div>
          <div className="form-grid">
            <label>
              First name <span className="required">*</span>
              <input autoFocus maxLength={120} onChange={(event) => setField("first_name", event.target.value)} required value={form.first_name} />
            </label>
            <label>
              Last name
              <input maxLength={120} onChange={(event) => setField("last_name", event.target.value)} value={form.last_name} />
            </label>
          </div>
          <label>
            Work email <span className="required">*</span>
            <input autoComplete="email" maxLength={255} onChange={(event) => setField("email", event.target.value)} required type="email" value={form.email} />
          </label>
          <div className="form-grid">
            <label>
              Job title
              <input maxLength={180} onChange={(event) => setField("job_title", event.target.value)} placeholder="e.g. VP of Engineering" value={form.job_title} />
            </label>
            <label>
              Lead source
              <input maxLength={80} onChange={(event) => setField("source", event.target.value)} value={form.source} />
            </label>
          </div>
          <label>
            Next follow-up
            <input
              onChange={(event) => setField("next_followup_at", event.target.value || null)}
              type="datetime-local"
              value={form.next_followup_at?.slice(0, 16) || ""}
            />
          </label>

          <div className="form-section-label company-label">COMPANY <span>OPTIONAL</span></div>
          <label>
            Company name
            <input maxLength={200} onChange={(event) => setField("company_name", event.target.value)} placeholder="e.g. Acme Inc." value={form.company_name} />
          </label>
          <div className="form-grid">
            <label>
              Website domain
              <input maxLength={255} onChange={(event) => setField("company_domain", event.target.value)} placeholder="acme.com" value={form.company_domain} />
            </label>
            <label>
              Industry
              <input maxLength={120} onChange={(event) => setField("company_industry", event.target.value)} placeholder="e.g. B2B SaaS" value={form.company_industry} />
            </label>
          </div>
          {error && <div className="form-error" role="alert">{error}</div>}
          <div className="modal-actions">
            <button className="button button-quiet" onClick={onClose} type="button">Cancel</button>
            <button className="button button-primary" disabled={saving} type="submit">
              {saving ? "Saving…" : "Create lead"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
