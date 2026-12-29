import { useCallback, useEffect, useRef, useState, type ChangeEvent, type FormEvent, type ReactNode } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  CalendarClock,
  Check,
  Clock3,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Command,
  FileUp,
  Filter,
  LayoutDashboard,
  LoaderCircle,
  Plus,
  RefreshCw,
  RotateCw,
  Search,
  Settings2,
  Sparkles,
  UserRound,
  UsersRound,
  Webhook,
  X,
} from "lucide-react";
import {
  archiveLead,
  createLead,
  getAnalytics,
  getAuditHistory,
  getHealth,
  getLead,
  getLeads,
  getWorkflows,
  importLeads,
  restoreLead,
  retryWorkflow,
  scoreLead,
  scoreLeads,
  updateLead,
  updateLeadStatus,
} from "./api";
import { LeadDetailPanel } from "./components/LeadDetailPanel";
import { LeadDialog } from "./components/LeadDialog";
import { LeadTable } from "./components/LeadTable";
import type {
  AuditHistoryItem,
  CreateLeadInput,
  AnalyticsOverview,
  HealthStatus,
  ImportSummary,
  Lead,
  LeadDetail,
  LeadStatus,
  PaginatedResponse,
  WorkflowExecution,
} from "./types";

type View = "overview" | "leads" | "activity";
interface WorkspaceProfile {
  displayName: string;
  email: string;
}

const PAGE_SIZE = 20;
const PROFILE_STORAGE_KEY = "orbit.workspace-profile";
const DEFAULT_PROFILE: WorkspaceProfile = { displayName: "GTM Team", email: "" };

function readWorkspaceProfile(): WorkspaceProfile {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(PROFILE_STORAGE_KEY) || "null");
    if (
      typeof stored === "object"
      && stored !== null
      && "displayName" in stored
      && typeof stored.displayName === "string"
      && "email" in stored
      && typeof stored.email === "string"
    ) {
      return { displayName: stored.displayName, email: stored.email };
    }
  } catch {
    return DEFAULT_PROFILE;
  }
  return DEFAULT_PROFILE;
}

function initials(name: string): string {
  return name.trim().split(/\s+/).slice(0, 2).map((part) => part.charAt(0)).join("").toUpperCase() || "GT";
}

const emptyAnalytics: AnalyticsOverview = {
  total_leads: 0,
  qualified_leads: 0,
  hot_leads: 0,
  due_followups: 0,
  scored_leads: 0,
  average_score: null,
  pipeline: [],
  recent_activity: [],
};

const statusNames: Record<LeadStatus, string> = {
  new: "New",
  qualified: "Qualified",
  nurturing: "Nurturing",
  disqualified: "Disqualified",
  contacted: "Contacted",
  converted: "Converted",
};

function getGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function formatNumber(value: number): string {
  return new Intl.NumberFormat().format(value);
}

export default function App() {
  const [view, setView] = useState<View>("overview");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<LeadStatus | "">("");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<PaginatedResponse<Lead>>({
    items: [],
    total: 0,
    page: 1,
    page_size: PAGE_SIZE,
    pages: 0,
  });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthChecked, setHealthChecked] = useState(false);
  const [analytics, setAnalytics] = useState<AnalyticsOverview>(emptyAnalytics);
  const [workflows, setWorkflows] = useState<WorkflowExecution[]>([]);
  const [dashboardLoading, setDashboardLoading] = useState(true);
  const [dashboardError, setDashboardError] = useState("");
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [workflowStatus, setWorkflowStatus] = useState("");
  const [selectedLead, setSelectedLead] = useState<LeadDetail | null>(null);
  const [drawerBusy, setDrawerBusy] = useState(false);
  const [scoring, setScoring] = useState(false);
  const [showLeadDialog, setShowLeadDialog] = useState(false);
  const [importSummary, setImportSummary] = useState<ImportSummary | null>(null);
  const [toast, setToast] = useState("");
  const [profile, setProfile] = useState<WorkspaceProfile>(readWorkspaceProfile);
  const [showProfile, setShowProfile] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(profile));
  }, [profile]);

  const loadLeads = useCallback(async (quiet = false) => {
    if (quiet) setRefreshing(true);
    else setLoading(true);
    setError("");
    try {
      const data = await getLeads({
        page,
        pageSize: PAGE_SIZE,
        search: search.trim(),
        status: statusFilter,
        includeArchived,
      });
      setResult(data);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load leads.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [includeArchived, page, search, statusFilter]);

  const loadDashboard = useCallback(async (quiet = false) => {
    if (!quiet) setDashboardLoading(true);
    setDashboardError("");
    try {
      const [overview, workflowPage] = await Promise.all([
        getAnalytics(),
        getWorkflows({ page: 1, pageSize: 20 }),
      ]);
      setAnalytics(overview);
      setWorkflows(workflowPage.items);
      setLastUpdated(new Date());
    } catch (caught) {
      setDashboardError(caught instanceof Error ? caught.message : "Could not load live dashboard data.");
    } finally {
      setDashboardLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void loadLeads(), search ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [loadLeads, search]);

  useEffect(() => {
    void loadDashboard();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void loadLeads(true);
        void loadDashboard(true);
      }
    }, 30_000);
    return () => window.clearInterval(timer);
  }, [loadDashboard, loadLeads]);

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch(() => setHealth(null))
      .finally(() => setHealthChecked(true));
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 3800);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const leads = result.items;
  async function handleCreateLead(payload: CreateLeadInput) {
    await createLead(payload);
    setShowLeadDialog(false);
    setToast("Lead created and saved.");
    if (page !== 1) setPage(1);
    else await loadLeads(true);
    await loadDashboard(true);
  }

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      const summary = await importLeads(file);
      setImportSummary(summary);
      if (page !== 1) setPage(1);
      else await loadLeads(true);
      await loadDashboard(true);
    } catch (caught) {
      setToast(caught instanceof Error ? `Import failed: ${caught.message}` : "Import failed.");
    }
  }

  async function openLead(lead: Lead) {
    setDrawerBusy(true);
    try {
      setSelectedLead(await getLead(lead.id));
    } catch (caught) {
      setToast(caught instanceof Error ? caught.message : "Could not load lead details.");
    } finally {
      setDrawerBusy(false);
    }
  }

  async function refreshSelectedLead(id = selectedLead?.id) {
    if (!id) return;
    const updated = await getLead(id);
    setSelectedLead(updated);
    await loadLeads(true);
    await loadDashboard(true);
  }

  async function handleScoreAll() {
    if (!leads.length) return;
    setScoring(true);
    try {
      const response = await scoreLeads(leads.map((lead) => lead.id));
      setToast(`${response.scored_count} lead${response.scored_count === 1 ? "" : "s"} scored.`);
      await loadLeads(true);
      await loadDashboard(true);
      if (selectedLead) await refreshSelectedLead(selectedLead.id);
    } catch (caught) {
      setToast(caught instanceof Error ? `Scoring failed: ${caught.message}` : "Scoring failed.");
    } finally {
      setScoring(false);
    }
  }

  async function handleScoreSelected() {
    if (!selectedLead) return;
    setDrawerBusy(true);
    try {
      await scoreLead(selectedLead.id);
      await refreshSelectedLead(selectedLead.id);
      setToast("Lead score updated.");
    } catch (caught) {
      setToast(caught instanceof Error ? `Scoring failed: ${caught.message}` : "Scoring failed.");
    } finally {
      setDrawerBusy(false);
    }
  }

  async function handleStatusChange(status: LeadStatus) {
    if (!selectedLead) return;
    setDrawerBusy(true);
    try {
      await updateLeadStatus(selectedLead.id, status);
      await refreshSelectedLead(selectedLead.id);
      setToast(`Lead moved to ${statusNames[status]}.`);
    } catch (caught) {
      setToast(caught instanceof Error ? caught.message : "Could not update lead status.");
    } finally {
      setDrawerBusy(false);
    }
  }

  async function handleArchive() {
    if (!selectedLead) return;
    setDrawerBusy(true);
    try {
      if (selectedLead.is_archived) await restoreLead(selectedLead.id);
      else await archiveLead(selectedLead.id);
      const wasArchived = selectedLead.is_archived;
      setSelectedLead(null);
      setToast(wasArchived ? "Lead restored." : "Lead archived.");
      await loadLeads(true);
      await loadDashboard(true);
    } catch (caught) {
      setToast(caught instanceof Error ? caught.message : "Could not update this lead.");
    } finally {
      setDrawerBusy(false);
    }
  }

  async function handleFollowupChange(value: string | null) {
    if (!selectedLead) return;
    setDrawerBusy(true);
    try {
      await updateLead(selectedLead.id, { next_followup_at: value });
      await refreshSelectedLead(selectedLead.id);
      setToast(value ? "Follow-up reminder saved." : "Follow-up reminder cleared.");
    } catch (caught) {
      setToast(caught instanceof Error ? caught.message : "Could not update follow-up.");
    } finally {
      setDrawerBusy(false);
    }
  }

  async function handleRetryWorkflow(id: string) {
    try {
      await retryWorkflow(id);
      setToast("Workflow retry completed.");
    } catch (caught) {
      setToast(caught instanceof Error ? `Retry failed: ${caught.message}` : "Retry failed.");
    } finally {
      await loadDashboard(true);
    }
  }

  async function refreshEverything() {
    await Promise.all([loadLeads(true), loadDashboard(true)]);
  }

  function changeView(nextView: View) {
    setView(nextView);
    setSearch("");
    setStatusFilter("");
    setIncludeArchived(false);
    setPage(1);
  }

  return (
    <div className="app-shell min-h-screen bg-[#f7f8f6] text-[#17241f]">
      <aside className="sidebar">
        <a aria-label="Orbit home" className="brand" href="#" onClick={(event) => { event.preventDefault(); changeView("overview"); }}>
          <span className="brand-mark"><Command size={17} strokeWidth={2.5} /></span>
          <span>orbit<span className="brand-period">.</span></span>
        </a>
        <div className="workspace-switcher">
          <span className="workspace-logo">S</span>
          <span className="workspace-copy"><strong>Sales workspace</strong><small>Lead management</small></span>
          <ChevronDown size={15} />
        </div>
        <div className="side-label">WORKSPACE</div>
        <nav aria-label="Main navigation" className="side-nav">
          <button aria-label="Overview" className={`nav-item ${view === "overview" ? "nav-active" : ""}`} onClick={() => changeView("overview")}>
            <LayoutDashboard size={17} /><span>Overview</span>
          </button>
          <button aria-label="Leads" className={`nav-item ${view === "leads" ? "nav-active" : ""}`} onClick={() => changeView("leads")}>
            <UsersRound size={17} /><span>Leads</span><span className="nav-count">{formatNumber(result.total)}</span>
          </button>
        </nav>
        <div className="side-label side-label-lower">OPERATIONS</div>
        <nav aria-label="Operations navigation" className="side-nav">
          <button aria-label="Activity and history" className={`nav-item ${view === "activity" ? "nav-active" : ""}`} onClick={() => changeView("activity")}>
          <Activity size={17} /><span>Activity &amp; history</span><span className="nav-count">{workflows.length}</span>
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="help-card">
            <span className="help-icon"><CircleHelp size={17} /></span>
            <div><strong>Need a hand?</strong><span>Explore the API docs</span></div>
            <a aria-label="Open API documentation" href="http://127.0.0.1:8000/docs" rel="noreferrer" target="_blank"><ArrowRight size={15} /></a>
          </div>
          <button aria-label="Open user profile" className="user-profile user-profile-button" onClick={() => setShowProfile(true)}>
            <span className="user-avatar">{initials(profile.displayName)}</span>
            <span className="user-copy"><strong>{profile.displayName}</strong><small>{profile.email || "Local workspace profile"}</small></span>
            <Settings2 className="sidebar-settings" size={17} />
          </button>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><span className="crumb-slash">/</span><strong>{view === "overview" ? "Overview" : view === "leads" ? "Leads" : "Activity & history"}</strong></div>
          <div className="topbar-actions">
            <div className={`connection-status ${health?.database.connected ? "connected" : healthChecked ? "disconnected" : ""}`}>
              <span className="connection-dot" />{health?.database.connected ? "API connected" : health ? "Database offline" : healthChecked ? "API unavailable" : "Checking API"}
            </div>
            <button aria-label="Refresh dashboard data" className="icon-button" disabled={refreshing} onClick={() => void refreshEverything()} title="Refresh now">
              <RefreshCw className={refreshing ? "spin" : ""} size={16} />
            </button>
            <button aria-label="Open user profile" className="topbar-avatar profile-trigger" onClick={() => setShowProfile(true)}>{initials(profile.displayName)}</button>
          </div>
        </header>

        <div className="page-content">
          {view === "overview" ? (
            <Overview
              analytics={analytics}
              dashboardError={dashboardError}
              dashboardLoading={dashboardLoading}
              lastUpdated={lastUpdated}
              leads={leads}
              leadLoading={loading}
              onRefresh={() => void refreshEverything()}
              onAdd={() => setShowLeadDialog(true)}
              onOpenLead={openLead}
              onScoreAll={handleScoreAll}
              onViewActivity={() => changeView("activity")}
              onViewLeads={() => changeView("leads")}
              scoring={scoring}
              workflows={workflows}
            />
          ) : view === "leads" ? (
            <section className="leads-page">
              <div className="page-heading">
                <div>
                  <div className="eyebrow">PIPELINE</div>
                  <h1>Your leads<span className="heading-period">.</span></h1>
                  <p>Manage your contacts, keep records current, and prioritize the right conversations.</p>
                </div>
                <div className="heading-actions">
                  <button className="button button-outline" disabled={refreshing} onClick={() => fileInput.current?.click()}>
                    {refreshing ? <LoaderCircle className="spin" size={16} /> : <FileUp size={16} />}Import CSV
                  </button>
                  <button className="button button-primary" onClick={() => setShowLeadDialog(true)}><Plus size={17} />Add lead</button>
                </div>
              </div>
              <div className="lead-toolbar">
                <label className="search-field">
                  <Search size={16} />
                  <input aria-label="Search leads" onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Search name, email or company" value={search} />
                  {search && <button aria-label="Clear search" onClick={() => setSearch("")} type="button"><X size={14} /></button>}
                </label>
                <label className="filter-field">
                  <Filter size={15} />
                  <select aria-label="Filter by status" onChange={(event) => { setStatusFilter(event.target.value as LeadStatus | ""); setPage(1); }} value={statusFilter}>
                    <option value="">All statuses</option>
                    {Object.entries(statusNames).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
                  </select>
                  <ChevronDown size={14} />
                </label>
                <label className="archived-toggle">
                  <input checked={includeArchived} onChange={(event) => { setIncludeArchived(event.target.checked); setPage(1); }} type="checkbox" />
                  <span>Include archived</span>
                </label>
                <button className="button button-quiet refresh-button" disabled={refreshing} onClick={() => void loadLeads(true)}>
                  <RefreshCw className={refreshing ? "spin" : ""} size={15} />Refresh
                </button>
              </div>
              <div className="table-card">
                <div className="table-card-heading">
                  <div><h2>All leads <span>{formatNumber(result.total)}</span></h2><p>{result.total ? `Showing page ${page} of ${result.pages}` : "No results for this view"}</p></div>
                  {leads.length > 0 && <button className="button button-outline button-small" disabled={scoring} onClick={() => void handleScoreAll()}>
                    {scoring ? <LoaderCircle className="spin" size={14} /> : <Sparkles size={14} />}Score this page
                  </button>}
                </div>
                {error ? <ErrorPanel message={error} onRetry={() => void loadLeads()} /> : loading ? <TableSkeleton /> : <LeadTable leads={leads} onSelect={openLead} />}
                {!loading && !error && result.pages > 1 && (
                  <div className="pagination">
                    <span>Page {page} of {result.pages} · {formatNumber(result.total)} leads</span>
                    <div>
                      <button aria-label="Previous page" className="pagination-button" disabled={page <= 1} onClick={() => setPage((current) => Math.max(1, current - 1))}><ChevronLeft size={17} /></button>
                      <button aria-label="Next page" className="pagination-button" disabled={page >= result.pages} onClick={() => setPage((current) => Math.min(result.pages, current + 1))}><ChevronRight size={17} /></button>
                    </div>
                  </div>
                )}
              </div>
              {!loading && !error && leads.length === 0 && (
                <div className="first-lead-hint"><Sparkles size={15} /><span>Bring your pipeline into focus.</span><button onClick={() => fileInput.current?.click()}>Import a CSV</button><span>or</span><button onClick={() => setShowLeadDialog(true)}>add your first lead</button></div>
              )}
            </section>
          ) : <ActivityPage
            onRetry={(id) => void handleRetryWorkflow(id)}
            statusFilter={workflowStatus}
            setStatusFilter={setWorkflowStatus}
          />}
        </div>
        <footer className="page-footer"><span>Orbit Sales Workspace</span><span>Lead scores are rules-based guidance, not predicted conversion rates.</span></footer>
      </main>

      <input accept=".csv,text/csv" className="visually-hidden" onChange={(event) => void handleFileChange(event)} ref={fileInput} type="file" />
      {showLeadDialog && <LeadDialog onClose={() => setShowLeadDialog(false)} onSubmit={handleCreateLead} />}
      {showProfile && <ProfileDialog
        onClose={() => setShowProfile(false)}
        onOpenHistory={() => { setShowProfile(false); changeView("activity"); }}
        onSave={(nextProfile) => {
          setProfile(nextProfile);
          setShowProfile(false);
          setToast("Local profile saved in this browser.");
        }}
        profile={profile}
      />}
      {selectedLead && <LeadDetailPanel
        busy={drawerBusy}
        lead={selectedLead}
        onArchive={() => void handleArchive()}
        onClose={() => setSelectedLead(null)}
        onFollowupChange={(value) => void handleFollowupChange(value)}
        onProfileUpdated={() => void refreshSelectedLead(selectedLead.id)}
        onScore={() => void handleScoreSelected()}
        onStatusChange={(status) => void handleStatusChange(status)}
      />}
      {importSummary && <ImportResults summary={importSummary} onClose={() => setImportSummary(null)} />}
      {toast && <div className={`toast ${toast.includes("failed:") ? "toast-error" : ""}`} role={toast.includes("failed:") ? "alert" : "status"}>
        {toast.includes("failed:") ? <CircleHelp size={16} /> : <Check size={16} />}
        <span>{toast}</span>
        <button aria-label="Dismiss notification" onClick={() => setToast("")}><X size={15} /></button>
      </div>}
    </div>
  );
}

interface OverviewProps {
  analytics: AnalyticsOverview;
  dashboardError: string;
  dashboardLoading: boolean;
  lastUpdated: Date | null;
  leads: Lead[];
  leadLoading: boolean;
  onRefresh: () => void;
  onAdd: () => void;
  onOpenLead: (lead: Lead) => void;
  onScoreAll: () => void;
  onViewActivity: () => void;
  onViewLeads: () => void;
  scoring: boolean;
  workflows: WorkflowExecution[];
}

function Overview({
  analytics,
  dashboardError,
  dashboardLoading,
  lastUpdated,
  leads,
  leadLoading,
  onRefresh,
  onAdd,
  onOpenLead,
  onScoreAll,
  onViewActivity,
  onViewLeads,
  scoring,
  workflows,
}: OverviewProps) {
  const statusCounts = analytics.pipeline;
  const statusLabels = statusNames;
  const filteredWorkflows = workflows.slice(0, 5);
  return (
    <section className="overview-page">
      <div className="overview-heading">
        <div>
          <div className="eyebrow">LIVE PIPELINE · {lastUpdated ? `UPDATED ${lastUpdated.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : "CONNECTING"}</div>
          <h1>{getGreeting()}<span className="heading-period">.</span></h1>
          <p>Your current lead activity, scoring coverage, and follow-ups due.</p>
        </div>
        <div className="heading-actions">
          <button className="button button-outline" disabled={dashboardLoading} onClick={onRefresh}>
            <RefreshCw className={dashboardLoading ? "spin" : ""} size={15} />Refresh
          </button>
          <button className="button button-outline" onClick={onViewLeads}><UsersRound size={16} />View leads</button>
          <button className="button button-primary" onClick={onAdd}><Plus size={17} />Add lead</button>
        </div>
      </div>
      {dashboardError && <ErrorPanel message={dashboardError} onRetry={onRefresh} />}
      <div className="welcome-banner">
        <div className="welcome-copy">
          <span className="banner-kicker"><span />GTM SIGNALS</span>
          <h2>Know where to<br />focus <em>next.</em></h2>
          <p>Use your actual pipeline and transparent scoring to prioritize the next conversation.</p>
          <button className="banner-button" disabled={!leads.length || scoring} onClick={onScoreAll}>
            {scoring ? <LoaderCircle className="spin" size={15} /> : <Sparkles size={15} />}
            {scoring ? "Scoring leads…" : `Score ${leads.length} on this page`}<ArrowRight size={15} />
          </button>
        </div>
        <div aria-hidden="true" className="banner-art">
          <div className="orbit orbit-one" /><div className="orbit orbit-two" />
          <div className="art-center"><Activity size={27} /></div>
          <span className="art-node node-one"><UsersRound size={17} /></span>
          <span className="art-node node-two"><CalendarClock size={17} /></span>
          <span className="art-node node-three"><Check size={17} /></span>
          <span className="art-dot art-dot-one" /><span className="art-dot art-dot-two" />
        </div>
      </div>

      <div className="section-heading">
        <div><h2>Pipeline snapshot</h2><span>All active records · live database counts</span></div>
        <button className="text-button" onClick={onViewLeads}>See all leads <ArrowRight size={14} /></button>
      </div>
      <div className="metrics-grid">
        <MetricCard icon={<UsersRound size={17} />} label="Total leads" value={dashboardLoading ? "—" : formatNumber(analytics.total_leads)} foot="Active records" accent="mint" />
        <MetricCard icon={<Sparkles size={17} />} label="Hot leads" value={dashboardLoading ? "—" : formatNumber(analytics.hot_leads)} foot="Latest score ≥ 80" accent="amber" />
        <MetricCard icon={<CalendarClock size={17} />} label="Follow-ups due" value={dashboardLoading ? "—" : formatNumber(analytics.due_followups)} foot="Scheduled for now or earlier" accent="blue" />
        <MetricCard icon={<Check size={17} />} label="Qualified" value={dashboardLoading ? "—" : formatNumber(analytics.qualified_leads)} foot="Current lead status" accent="violet" />
        <MetricCard icon={<ArrowUpRight size={17} />} label="Average score" value={dashboardLoading || analytics.average_score === null ? "—" : String(analytics.average_score)} foot={`${formatNumber(analytics.scored_leads)} active leads scored`} accent="mint" />
      </div>

      <div className="overview-bottom-grid">
        <section className="content-card distribution-card">
          <div className="card-heading"><div><h2>Pipeline distribution</h2><p>All active leads by status</p></div><span className="card-icon"><Filter size={16} /></span></div>
          {dashboardLoading ? <div className="chart-skeleton" /> : statusCounts.length ? (
            <div className="distribution-content">
              <div className="distribution-bars">
                {statusCounts.map(({ status, count }) => (
                  <div className="distribution-row" key={status}>
                    <div className="distribution-label"><span className={`legend-dot status-color-${status}`} />{statusLabels[status]}<strong>{formatNumber(count)}</strong></div>
                    <div className="distribution-track"><span className={`status-color-${status}`} style={{ width: `${Math.max(2, (count / Math.max(analytics.total_leads, 1)) * 100)}%` }} /></div>
                  </div>
                ))}
              </div>
              <p className="chart-footnote">Calculated from active database records. Archived leads are excluded.</p>
            </div>
          ) : <div className="chart-empty">Add or import leads to see your pipeline distribution.</div>}
        </section>
        <section className="content-card recent-card">
          <div className="card-heading"><div><h2>Recent activity</h2><p>Real lead and import events</p></div><button aria-label="View workflow activity" className="icon-button card-action" onClick={onViewActivity}><ArrowRight size={17} /></button></div>
          {dashboardLoading ? <div className="recent-skeleton">{[1, 2, 3].map((item) => <div key={item} />)}</div> : analytics.recent_activity.length ? (
            <div className="recent-list">
              {analytics.recent_activity.slice(0, 5).map((item) => (
                <div className="recent-item activity-item" key={item.id}>
                  <span className="activity-icon"><Activity size={14} /></span>
                  <span className="recent-copy"><strong>{item.summary}</strong><span>{new Date(item.occurred_at).toLocaleString()}</span></span>
                </div>
              ))}
            </div>
          ) : <div className="recent-empty"><span className="empty-icon"><Activity size={18} /></span><strong>No activity recorded yet</strong><p>Lead changes, scoring and imports will appear here.</p></div>}
        </section>
      </div>
      <div className="overview-bottom-grid secondary-overview-grid">
        <section className="content-card recent-card">
          <div className="card-heading"><div><h2>Recently added leads</h2><p>Contacts from your live lead list</p></div><button aria-label="View all leads" className="icon-button card-action" onClick={onViewLeads}><ArrowRight size={17} /></button></div>
          {leadLoading ? <div className="recent-skeleton">{[1, 2, 3].map((item) => <div key={item} />)}</div> : leads.length ? (
            <div className="recent-list">
              {leads.slice(0, 4).map((lead) => (
                <button className="recent-item" key={lead.id} onClick={() => onOpenLead(lead)}>
                  <span className="avatar">{lead.first_name.charAt(0)}{lead.last_name.charAt(0)}</span>
                  <span className="recent-copy"><strong>{lead.first_name} {lead.last_name}</strong><span>{lead.company?.name || lead.email}</span></span>
                  {lead.latest_score ? <span className="recent-score">{lead.latest_score.score}</span> : <ArrowRight className="recent-arrow" size={15} />}
                </button>
              ))}
            </div>
          ) : <div className="recent-empty"><span className="empty-icon"><UsersRound size={18} /></span><strong>Your pipeline starts here</strong><p>Add a lead manually or import your CSV to get started.</p><button className="text-button" onClick={onAdd}>Add your first lead <ArrowRight size={14} /></button></div>}
        </section>
        <section className="content-card recent-card">
          <div className="card-heading"><div><h2>Latest workflow runs</h2><p>Imports, scoring, and webhooks</p></div><button aria-label="View all workflow runs" className="icon-button card-action" onClick={onViewActivity}><ArrowRight size={17} /></button></div>
          {dashboardLoading ? <div className="recent-skeleton">{[1, 2, 3].map((item) => <div key={item} />)}</div> : filteredWorkflows.length ? (
            <div className="recent-list">
              {filteredWorkflows.map((run) => (
                <div className="recent-item activity-item" key={run.id}>
                  <span className={`workflow-mark workflow-${run.status}`}><Activity size={13} /></span>
                  <span className="recent-copy"><strong>{run.workflow_name.replaceAll("_", " ")}</strong><span>{run.status} · {new Date(run.created_at).toLocaleString()}</span></span>
                  <span className={`workflow-status workflow-status-${run.status}`}>{run.status}</span>
                </div>
              ))}
            </div>
          ) : <div className="recent-empty"><span className="empty-icon"><Clock3 size={18} /></span><strong>No workflow runs yet</strong><p>Imports, scoring, and webhook processing will be tracked here.</p></div>}
        </section>
      </div>
      <p className="scoring-disclaimer"><Sparkles size={14} /> Scores are heuristic ICP-fit guidance—not scientifically validated conversion predictions. Data refreshes every 30 seconds while this page is open.</p>
    </section>
  );
}

function ActivityPage({
  onRetry,
  statusFilter,
  setStatusFilter,
}: {
  onRetry: (id: string) => void;
  statusFilter: string;
  setStatusFilter: (status: string) => void;
}) {
  const [workflowPage, setWorkflowPage] = useState(1);
  const [workflowData, setWorkflowData] = useState<PaginatedResponse<WorkflowExecution> | null>(null);
  const [historyPage, setHistoryPage] = useState(1);
  const [historyData, setHistoryData] = useState<PaginatedResponse<AuditHistoryItem> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadPages = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    setError("");
    try {
      const [runs, audit] = await Promise.all([
        getWorkflows({ page: workflowPage, pageSize: PAGE_SIZE, status: statusFilter }),
        getAuditHistory({ page: historyPage, pageSize: PAGE_SIZE }),
      ]);
      setWorkflowData(runs);
      setHistoryData(audit);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load workflow history.");
    } finally {
      setLoading(false);
    }
  }, [historyPage, statusFilter, workflowPage]);

  useEffect(() => {
    void loadPages();
  }, [loadPages]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void loadPages(true);
    }, 30_000);
    return () => window.clearInterval(timer);
  }, [loadPages]);

  async function retry(id: string) {
    await onRetry(id);
    await loadPages(true);
  }

  const visibleWorkflows = workflowData?.items ?? [];
  const workflowPages = workflowData?.pages ?? 0;
  const historyItems = historyData?.items ?? [];
  const historyPages = historyData?.pages ?? 0;

  return (
    <section className="activity-page">
      <div className="page-heading">
        <div><div className="eyebrow">AUTOMATION HEALTH</div><h1>Activity &amp; history<span className="heading-period">.</span></h1><p>Review every recorded workflow execution and audit event, including failures and retries.</p></div>
        <button className="button button-outline" disabled={loading} onClick={() => void loadPages()}><RefreshCw className={loading ? "spin" : ""} size={15} />Refresh</button>
      </div>
      {error && <ErrorPanel message={error} onRetry={() => void loadPages()} />}
      <div className="activity-toolbar">
        <div><h2>Workflow executions</h2><p>{workflowData ? `${formatNumber(workflowData.total)} recorded runs` : "Loading saved runs"} · page {workflowPage} of {Math.max(workflowPages, 1)}</p></div>
        <label className="filter-field">
          <Filter size={15} />
          <select aria-label="Filter workflow status" onChange={(event) => { setStatusFilter(event.target.value); setWorkflowPage(1); }} value={statusFilter}>
            <option value="">All statuses</option>
            <option value="succeeded">Succeeded</option>
            <option value="running">Running</option>
            <option value="failed">Failed</option>
            <option value="pending">Pending</option>
          </select>
          <ChevronDown size={14} />
        </label>
      </div>
      <div className="workflow-list">
        {loading && !workflowData ? <TableSkeleton /> : visibleWorkflows.length ? visibleWorkflows.map((run) => {
          const canRetry = run.status === "failed"
            && ((run.workflow_name === "lead_scoring_batch" && Array.isArray(run.payload_summary.lead_ids))
              || run.workflow_name === "company_enrichment")
            && run.attempt_count < run.max_attempts;
          const retryNeedsUpload = run.status === "failed" && run.workflow_name === "csv_lead_import";
          return (
            <article className="workflow-card" key={run.id}>
              <span className={`workflow-mark workflow-${run.status}`}><Activity size={16} /></span>
              <div className="workflow-main">
                <div className="workflow-title-row">
                  <h3>{run.workflow_name.replaceAll("_", " ")}</h3>
                  <span className={`workflow-status workflow-status-${run.status}`}>{run.status}</span>
                  <span className="workflow-trigger">{run.trigger_type}</span>
                </div>
                <p>{workflowDescription(run)}</p>
                {run.error_message && <div className="workflow-error"><CircleHelp size={13} />{run.error_message}</div>}
                <div className="workflow-meta">
                  <span>Started {run.started_at ? new Date(run.started_at).toLocaleString() : new Date(run.created_at).toLocaleString()}</span>
                  <span>Attempt {run.attempt_count}/{run.max_attempts}</span>
                  {run.finished_at && <span>Finished {new Date(run.finished_at).toLocaleTimeString()}</span>}
                  <span>Duration {formatDuration(run.duration_ms)}</span>
                </div>
              </div>
              {canRetry ? <button className="button button-outline button-small" onClick={() => void retry(run.id)}><RotateCw size={13} />Retry run</button>
                : retryNeedsUpload ? <span className="retry-note">Upload the CSV again to retry</span> : null}
            </article>
          );
        }) : <div className="workflow-empty"><Clock3 size={23} /><strong>No matching workflow runs</strong><span>Successful imports and batch scoring are recorded here automatically.</span></div>}
      </div>
      <PaginationControls page={workflowPage} pages={workflowPages} onChange={setWorkflowPage} total={workflowData?.total ?? 0} label="workflow runs" />
      <section className="audit-history">
        <div className="activity-toolbar">
          <div><h2>Audit history</h2><p>{historyData ? `${formatNumber(historyData.total)} recorded events · page ${historyPage} of ${Math.max(historyPages, 1)}` : "Loading saved activity"} </p></div>
        </div>
        <div className="workflow-list audit-list">
          {loading && !historyData ? <TableSkeleton /> : historyItems.length ? historyItems.map((item) => (
            <article className="audit-row" key={item.id}>
              <span className="activity-icon"><Activity size={14} /></span>
              <span className="audit-copy">
                <strong>{item.action.replaceAll(".", " ").replaceAll("_", " ")}</strong>
                <span>{item.entity_type.replaceAll("_", " ")} · {item.entity_id}</span>
              </span>
              <time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time>
            </article>
          )) : <div className="workflow-empty"><Clock3 size={23} /><strong>No audit activity yet</strong><span>Recorded lead and workflow changes will appear here.</span></div>}
        </div>
        <PaginationControls page={historyPage} pages={historyPages} onChange={setHistoryPage} total={historyData?.total ?? 0} label="audit events" />
      </section>
      <section className="webhook-card">
        <div className="webhook-icon"><Webhook size={18} /></div>
        <div className="webhook-copy"><h2>Signed lead webhooks</h2><p>Receive authenticated <code>lead.created</code> events with idempotent event IDs.</p></div>
        <div className="webhook-endpoint"><span>POST endpoint</span><code>/api/v1/webhooks/lead-events</code><span>HMAC-SHA256 · configure <code>WEBHOOK_SECRET</code> on the backend</span></div>
      </section>
    </section>
  );
}

function PaginationControls({
  page,
  pages,
  total,
  label,
  onChange,
}: {
  page: number;
  pages: number;
  total: number;
  label: string;
  onChange: (page: number) => void;
}) {
  if (pages <= 1) return null;
  return (
    <div className="pagination">
      <span>Page {page} of {pages} · {formatNumber(total)} {label}</span>
      <div>
        <button aria-label={`Previous ${label} page`} className="pagination-button" disabled={page <= 1} onClick={() => onChange(Math.max(1, page - 1))}><ChevronLeft size={17} /></button>
        <button aria-label={`Next ${label} page`} className="pagination-button" disabled={page >= pages} onClick={() => onChange(Math.min(pages, page + 1))}><ChevronRight size={17} /></button>
      </div>
    </div>
  );
}

function formatDuration(duration: number | null): string {
  if (duration === null) return "In progress";
  if (duration < 1000) return `${duration} ms`;
  const seconds = duration / 1000;
  return seconds < 60 ? `${seconds.toFixed(1)} s` : `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
}

function ProfileDialog({
  profile,
  onClose,
  onSave,
  onOpenHistory,
}: {
  profile: WorkspaceProfile;
  onClose: () => void;
  onSave: (profile: WorkspaceProfile) => void;
  onOpenHistory: () => void;
}) {
  const [displayName, setDisplayName] = useState(profile.displayName);
  const [email, setEmail] = useState(profile.email);
  const [error, setError] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = displayName.trim();
    if (!name) {
      setError("Enter a display name.");
      return;
    }
    onSave({ displayName: name, email: email.trim() });
  }

  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section aria-labelledby="profile-title" aria-modal="true" className="modal-card profile-dialog" role="dialog">
        <div className="modal-heading">
          <div className="modal-icon"><UserRound size={18} /></div>
          <div><h2 id="profile-title">Workspace profile</h2><p>Local profile · saved in this browser only</p></div>
          <button aria-label="Close profile" className="icon-button" onClick={onClose}><X size={18} /></button>
        </div>
        <form className="profile-form" onSubmit={submit}>
          <label>Display name<input autoComplete="name" maxLength={100} onChange={(event) => setDisplayName(event.target.value)} required value={displayName} /></label>
          <label>Email (optional)<input autoComplete="email" maxLength={254} onChange={(event) => setEmail(event.target.value)} type="email" value={email} /></label>
          <p>There is no sign-in or account identity configured in this local workspace.</p>
          {error && <div className="form-error" role="alert">{error}</div>}
          <div className="profile-actions">
            <button className="button button-outline" onClick={onOpenHistory} type="button"><Activity size={14} />Open activity history</button>
            <button className="button button-primary" type="submit">Save profile</button>
          </div>
        </form>
      </section>
    </div>
  );
}

function workflowDescription(run: WorkflowExecution): string {
  if (run.workflow_name === "csv_lead_import") {
    const imported = run.payload_summary.imported_count;
    const errors = run.payload_summary.error_count;
    return `${String(imported ?? 0)} imported · ${String(errors ?? 0)} row errors`;
  }
  if (run.workflow_name === "lead_scoring_batch") {
    return `${String(run.payload_summary.scored_count ?? run.payload_summary.requested_count ?? 0)} leads scored`;
  }
  return "Execution recorded by the backend.";
}

function MetricCard({
  icon,
  label,
  value,
  foot,
  accent,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  foot: string;
  accent: string;
}) {
  return (
    <article className={`metric-card metric-${accent}`}>
      <div className="metric-top"><span className="metric-icon">{icon}</span><span className="metric-label">{label}</span></div>
      <strong className="metric-value">{value}</strong>
      <span className="metric-foot">{foot}</span>
    </article>
  );
}

function TableSkeleton() {
  return <div aria-label="Loading leads" className="table-skeleton">{[1, 2, 3, 4, 5].map((item) => <div className="skeleton-row" key={item}><span /><span /><span /><span /></div>)}</div>;
}

function ErrorPanel({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <div className="error-panel"><CircleHelp size={18} /><div><strong>We couldn’t load your leads</strong><span>{message}</span></div><button className="button button-outline button-small" onClick={onRetry}>Try again</button></div>;
}

function ImportResults({ summary, onClose }: { summary: ImportSummary; onClose: () => void }) {
  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section aria-labelledby="import-result-title" aria-modal="true" className="modal-card import-result-card" role="dialog">
        <div className="modal-heading">
          <div className="modal-icon"><FileUp size={19} /></div>
          <div><h2 id="import-result-title">Import complete</h2><p>{summary.filename}</p></div>
          <button aria-label="Close import results" className="icon-button" onClick={onClose}><X size={18} /></button>
        </div>
        <div className="import-stats">
          <div><strong>{summary.imported_count}</strong><span>Imported</span></div>
          <div><strong>{summary.duplicate_count}</strong><span>Duplicates</span></div>
          <div><strong>{summary.error_count}</strong><span>Row errors</span></div>
        </div>
        <p className="import-total">{summary.total_rows} data rows processed. Invalid and duplicate rows were reported by the API.</p>
        {summary.enrichment_execution_ids.length > 0 && <p className="import-enrichment">
          Company enrichment queued for {summary.enrichment_execution_ids.length} company records; progress is visible in Activity &amp; history.
        </p>}
        {summary.enrichment_skipped_count > 0 && summary.enrichment_skipped_reason && <p className="import-enrichment import-enrichment-warning">
          {summary.enrichment_skipped_count} companies were not enriched. {summary.enrichment_skipped_reason}
        </p>}
        {summary.errors.length > 0 && <div className="import-errors">
          <h3>Rows needing attention</h3>
          <div className="import-error-list">{summary.errors.slice(0, 8).map((row) => <div key={`${row.row_number}-${row.code}`}><span>Row {row.row_number}</span><strong>{row.reason}</strong></div>)}</div>
          {summary.errors.length > 8 && <span className="more-errors">and {summary.errors.length - 8} more row errors</span>}
        </div>}
        <div className="modal-actions"><button className="button button-primary" onClick={onClose}>Done</button></div>
      </section>
    </div>
  );
}
