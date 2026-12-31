/**
 * Complete Owner Home Page:
 * - Dashboard (Recharts analytics & KPIs)
 * - Impact (Project evaluation metrics)
 * - Residents & Join Code (approvals, copy/regenerate code with expiry)
 * - Weekly Menu Editor (7 days × 4 meals)
 * - Complaints (filter, status updates, replies, view escalation report)
 */

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  CalendarDays,
  Check,
  Copy,
  KeyRound,
  MessageSquareWarning,
  RefreshCw,
  Save,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { apiFetch } from "../api/client";
import { ComplaintCard } from "../components/ComplaintCard";
import { EscalationModal } from "../components/EscalationModal";
import { Layout } from "../components/Layout";
import { OwnerDashboardPanel } from "../components/OwnerDashboardPanel";
import { OwnerImpactPanel } from "../components/OwnerImpactPanel";
import { Alert, Spinner, StatusBadge } from "../components/ui";
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_STATUSES,
  DAY_NAMES,
  MEAL_TYPES,
} from "../utils/constants";

const RESIDENT_TABS = [
  { key: "pending", label: "Pending" },
  { key: "active", label: "Approved" },
  { key: "rejected", label: "Rejected" },
  { key: "removed", label: "Removed" },
];

export default function OwnerHomePage() {
  const [section, setSection] = useState("dashboard");
  const [pg, setPg] = useState(null);
  const [residents, setResidents] = useState([]);
  const [residentTab, setResidentTab] = useState("pending");
  const [expiresInDays, setExpiresInDays] = useState("");
  const [loading, setLoading] = useState(true);
  const [listLoading, setListLoading] = useState(false);
  const [actionBusyId, setActionBusyId] = useState(null);
  const [regenBusy, setRegenBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [feedback, setFeedback] = useState({ type: "", text: "" });

  const [menuDraft, setMenuDraft] = useState({});
  const [menuSaving, setMenuSaving] = useState(false);
  const [todayDayIdx, setTodayDayIdx] = useState(0);

  const [complaints, setComplaints] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [escalationComplaintId, setEscalationComplaintId] = useState(null);

  const loadPg = useCallback(async () => {
    const data = await apiFetch("/api/owner/pg");
    setPg(data);
  }, []);

  const loadResidents = useCallback(async (filter) => {
    setListLoading(true);
    try {
      const data = await apiFetch(`/api/owner/residents?status=${filter}`);
      setResidents(data);
    } finally {
      setListLoading(false);
    }
  }, []);

  const loadMenu = useCallback(async () => {
    const data = await apiFetch("/api/menu");
    setTodayDayIdx(data.today_day_of_week);
    const map = {};
    for (const slot of data.slots) {
      map[`${slot.day_of_week}-${slot.meal_type}`] = slot.items_text;
    }
    setMenuDraft(map);
  }, []);

  const loadComplaints = useCallback(async (statusVal = "", catVal = "") => {
    const params = new URLSearchParams();
    if (statusVal) params.set("status", statusVal);
    if (catVal) params.set("category", catVal);
    const qs = params.toString();
    const data = await apiFetch(`/api/complaints${qs ? `?${qs}` : ""}`);
    setComplaints(data);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        await Promise.all([
          loadPg(),
          loadResidents("pending"),
          loadMenu(),
          loadComplaints(),
        ]);
      } catch (err) {
        setFeedback({ type: "error", text: err.message });
      } finally {
        setLoading(false);
      }
    })();
  }, [loadPg, loadResidents, loadMenu, loadComplaints]);

  const handleResidentTabChange = async (tab) => {
    setResidentTab(tab);
    setFeedback({ type: "", text: "" });
    try {
      await loadResidents(tab);
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  };

  const handleCopyCode = async () => {
    if (!pg?.join_code) return;
    try {
      await navigator.clipboard.writeText(pg.join_code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setFeedback({
        type: "error",
        text: "Could not copy automatically. Please select the code.",
      });
    }
  };

  const handleRegenerateCode = async () => {
    setRegenBusy(true);
    setFeedback({ type: "", text: "" });
    try {
      const updated = await apiFetch("/api/owner/pg/regenerate-code", {
        method: "POST",
        body: { expires_in_days: expiresInDays ? Number(expiresInDays) : null },
      });
      setPg(updated);
      setFeedback({
        type: "success",
        text: `New PG code ${updated.join_code} generated. The old code no longer works.`,
      });
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setRegenBusy(false);
    }
  };

  const handleResidentAction = async (residentId, action) => {
    setActionBusyId(residentId);
    setFeedback({ type: "", text: "" });
    try {
      const result = await apiFetch(
        `/api/owner/residents/${residentId}/${action}`,
        { method: "POST" }
      );
      setFeedback({ type: "success", text: result.message });
      await Promise.all([loadPg(), loadResidents(residentTab)]);
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setActionBusyId(null);
    }
  };

  const handleSaveMenu = async () => {
    setMenuSaving(true);
    setFeedback({ type: "", text: "" });
    try {
      const slots = [];
      for (let day = 0; day < 7; day++) {
        for (const meal of MEAL_TYPES) {
          slots.push({
            day_of_week: day,
            meal_type: meal.key,
            items_text: menuDraft[`${day}-${meal.key}`] || "",
          });
        }
      }
      await apiFetch("/api/menu", { method: "PUT", body: { slots } });
      setFeedback({
        type: "success",
        text: "Weekly menu saved! Residents can see the updates now.",
      });
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setMenuSaving(false);
    }
  };

  const handleFilterChange = async (newStatus, newCat) => {
    setStatusFilter(newStatus);
    setCategoryFilter(newCat);
    try {
      await loadComplaints(newStatus, newCat);
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  };

  const handleStatusChange = async (complaintId, newStatus) => {
    setFeedback({ type: "", text: "" });
    try {
      const updated = await apiFetch(`/api/complaints/${complaintId}/status`, {
        method: "PATCH",
        body: { status: newStatus },
      });
      setComplaints((prev) =>
        prev.map((c) => (c.id === complaintId ? updated : c))
      );
      setFeedback({
        type: "success",
        text: `Complaint #${complaintId} updated to ${newStatus.replace("_", " ")}.`,
      });
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  };

  const handleReply = async (complaintId, message) => {
    setFeedback({ type: "", text: "" });
    try {
      const updated = await apiFetch(`/api/complaints/${complaintId}/replies`, {
        method: "POST",
        body: { message },
      });
      setComplaints((prev) =>
        prev.map((c) => (c.id === complaintId ? updated : c))
      );
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  };

  const getTabCount = (key) => (pg ? pg[`${key}_count`] ?? 0 : 0);

  if (loading) {
    return (
      <Layout>
        <Spinner label="Loading your PG dashboard..." />
      </Layout>
    );
  }

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex flex-col gap-1">
          <h1 className="text-2xl font-bold tracking-tight text-stone-900">
            {pg?.name}
          </h1>
          <p className="text-sm text-stone-500">{pg?.address}</p>
        </div>

        {/* Section Navigation */}
        <div className="flex flex-wrap gap-2 border-b border-stone-200 pb-3">
          {[
            { key: "dashboard", label: "Dashboard", icon: BarChart3 },
            { key: "impact", label: "Impact", icon: Activity },
            {
              key: "residents",
              label: `Residents (${pg?.pending_count ?? 0})`,
              icon: Users,
            },
            { key: "menu", label: "Weekly Menu", icon: CalendarDays },
            {
              key: "complaints",
              label: `Complaints (${complaints.length})`,
              icon: MessageSquareWarning,
            },
          ].map((item) => {
            const Icon = item.icon;
            const active = section === item.key;
            return (
              <button
                key={item.key}
                onClick={() => {
                  setSection(item.key);
                  setFeedback({ type: "", text: "" });
                }}
                className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-brand-700 text-white"
                    : "bg-stone-100 text-stone-700 hover:bg-stone-200"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        <Alert variant={feedback.type === "success" ? "success" : "error"}>
          {feedback.text}
        </Alert>

        {section === "dashboard" && <OwnerDashboardPanel />}
        {section === "impact" && <OwnerImpactPanel />}

        {section === "residents" && (
          <div className="space-y-6">
            <section className="card space-y-4">
              <div className="space-y-1">
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-brand-700">
                  <KeyRound className="h-3.5 w-3.5" />
                  Resident Join Code
                </div>
                <p className="text-sm text-stone-500">
                  Share this code with residents so they can request to join your PG.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <div className="rounded-xl border border-brand-200 bg-brand-50 px-5 py-3 font-mono text-2xl font-bold tracking-widest text-brand-900">
                  {pg?.join_code}
                </div>
                <button onClick={handleCopyCode} className="btn-secondary">
                  {copied ? (
                    <Check className="h-4 w-4 text-brand-700" />
                  ) : (
                    <Copy className="h-4 w-4" />
                  )}
                  <span>{copied ? "Copied!" : "Copy code"}</span>
                </button>
              </div>

              <p className="text-xs text-stone-500">
                {pg?.join_code_expires_at
                  ? `Expires on ${new Date(pg.join_code_expires_at).toLocaleString()}.`
                  : "This code does not expire until you regenerate it."}
              </p>

              <div className="flex flex-col gap-2 border-t border-stone-100 pt-4 sm:flex-row sm:items-center">
                <select
                  className="input-field sm:w-48"
                  value={expiresInDays}
                  onChange={(e) => setExpiresInDays(e.target.value)}
                >
                  <option value="">No expiry</option>
                  <option value="1">Expires in 1 day</option>
                  <option value="7">Expires in 7 days</option>
                  <option value="30">Expires in 30 days</option>
                  <option value="90">Expires in 90 days</option>
                </select>
                <button
                  onClick={handleRegenerateCode}
                  disabled={regenBusy}
                  className="btn-secondary"
                >
                  <RefreshCw className={`h-4 w-4 ${regenBusy ? "animate-spin" : ""}`} />
                  <span>{regenBusy ? "Regenerating..." : "Regenerate code"}</span>
                </button>
              </div>
            </section>

            <section className="card space-y-4">
              <h2 className="text-lg font-bold text-stone-900">Resident Management</h2>

              <div className="flex flex-wrap gap-2 border-b border-stone-200 pb-3">
                {RESIDENT_TABS.map((tab) => {
                  const active = residentTab === tab.key;
                  return (
                    <button
                      key={tab.key}
                      onClick={() => handleResidentTabChange(tab.key)}
                      className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium transition ${
                        active
                          ? "bg-brand-700 text-white"
                          : "bg-stone-100 text-stone-700 hover:bg-stone-200"
                      }`}
                    >
                      <span>{tab.label}</span>
                      <span
                        className={`rounded-full px-1.5 py-0.5 text-xs ${
                          active ? "bg-white/20 text-white" : "bg-white text-stone-600"
                        }`}
                      >
                        {getTabCount(tab.key)}
                      </span>
                    </button>
                  );
                })}
              </div>

              {listLoading ? (
                <Spinner label="Loading residents..." />
              ) : residents.length === 0 ? (
                <p className="rounded-xl border border-dashed border-stone-200 py-8 text-center text-sm text-stone-500">
                  No {residentTab} residents yet.
                </p>
              ) : (
                <ul className="divide-y divide-stone-100">
                  {residents.map((resident) => {
                    const busy = actionBusyId === resident.id;
                    return (
                      <li
                        key={resident.id}
                        className="flex flex-col gap-3 py-3.5 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-stone-900">
                              {resident.name}
                            </span>
                            <StatusBadge status={resident.status} />
                          </div>
                          <p className="text-xs text-stone-500">
                            Room {resident.room_number} · {resident.phone} ·{" "}
                            {resident.email}
                          </p>
                        </div>

                        <div className="flex flex-wrap gap-2">
                          {resident.status !== "active" && (
                            <button
                              disabled={busy}
                              onClick={() => handleResidentAction(resident.id, "approve")}
                              className="btn-primary px-3 py-1.5 text-xs"
                            >
                              <Check className="h-3.5 w-3.5" />
                              <span>Approve</span>
                            </button>
                          )}
                          {resident.status === "pending" && (
                            <button
                              disabled={busy}
                              onClick={() => handleResidentAction(resident.id, "reject")}
                              className="btn-danger px-3 py-1.5 text-xs"
                            >
                              <X className="h-3.5 w-3.5" />
                              <span>Reject</span>
                            </button>
                          )}
                          {resident.status === "active" && (
                            <button
                              disabled={busy}
                              onClick={() => handleResidentAction(resident.id, "remove")}
                              className="btn-secondary px-3 py-1.5 text-xs text-rose-700 hover:bg-rose-50"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              <span>Remove</span>
                            </button>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>
          </div>
        )}

        {section === "menu" && (
          <section className="card space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold text-stone-900">
                  Edit Weekly Menu
                </h2>
                <p className="text-xs text-stone-500">
                  Changes appear immediately to all approved residents.
                </p>
              </div>
              <button
                onClick={handleSaveMenu}
                disabled={menuSaving}
                className="btn-primary"
              >
                <Save className="h-4 w-4" />
                <span>{menuSaving ? "Saving..." : "Save weekly menu"}</span>
              </button>
            </div>

            <div className="space-y-4">
              {DAY_NAMES.map((dayName, dayIdx) => {
                const isToday = dayIdx === todayDayIdx;
                return (
                  <div
                    key={dayName}
                    className={`rounded-xl border p-4 space-y-3 ${
                      isToday ? "border-brand-300 bg-brand-50/40" : "border-stone-200"
                    }`}
                  >
                    <h3 className="flex items-center gap-2 font-bold text-stone-900">
                      <span>{dayName}</span>
                      {isToday && (
                        <span className="rounded-full bg-brand-700 px-2 py-0.5 text-[10px] font-semibold text-white">
                          Today
                        </span>
                      )}
                    </h3>
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                      {MEAL_TYPES.map((meal) => {
                        const key = `${dayIdx}-${meal.key}`;
                        return (
                          <label key={key} className="block space-y-1">
                            <span className="text-xs font-semibold text-stone-600">
                              {meal.label}
                            </span>
                            <input
                              type="text"
                              className="input-field py-2 text-xs"
                              placeholder="e.g., Idli, Sambar"
                              value={menuDraft[key] || ""}
                              onChange={(e) =>
                                setMenuDraft((prev) => ({
                                  ...prev,
                                  [key]: e.target.value,
                                }))
                              }
                            />
                          </label>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        {section === "complaints" && (
          <section className="space-y-4">
            <div className="card flex flex-wrap items-center gap-3 py-3">
              <select
                className="input-field w-auto py-1.5 text-xs"
                value={statusFilter}
                onChange={(e) => handleFilterChange(e.target.value, categoryFilter)}
              >
                <option value="">All statuses</option>
                {COMPLAINT_STATUSES.map((s) => (
                  <option key={s.key} value={s.key}>
                    {s.label}
                  </option>
                ))}
              </select>
              <select
                className="input-field w-auto py-1.5 text-xs"
                value={categoryFilter}
                onChange={(e) => handleFilterChange(statusFilter, e.target.value)}
              >
                <option value="">All categories</option>
                {COMPLAINT_CATEGORIES.map((c) => (
                  <option key={c.key} value={c.key}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>

            {complaints.length === 0 ? (
              <div className="card border-dashed text-center text-sm text-stone-500">
                No complaints match the current filter.
              </div>
            ) : (
              <div className="space-y-3">
                {complaints.map((complaint) => (
                  <ComplaintCard
                    key={complaint.id}
                    complaint={complaint}
                    isOwner
                    onStatusChange={handleStatusChange}
                    onReply={handleReply}
                    onOpenEscalation={setEscalationComplaintId}
                  />
                ))}
              </div>
            )}
          </section>
        )}
      </div>

      {escalationComplaintId !== null && (
        <EscalationModal
          complaintId={escalationComplaintId}
          isResident={false}
          onClose={() => setEscalationComplaintId(null)}
        />
      )}
    </Layout>
  );
}
