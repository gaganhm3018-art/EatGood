/**
 * Complete Resident Home Page:
 * - Tab 1: Today's Meals & Ratings (1–5 stars, once per meal/day) + 7-day menu
 * - Tab 2: My Complaints (raise complaint, replies, hygiene escalation + FSSAI report/ticket)
 * - Tab 3: SUS Survey (10 standard questions, automatic 0–100 score calculation)
 */

import { useCallback, useEffect, useState } from "react";
import { Award, CalendarDays, MessageSquareWarning, Star } from "lucide-react";
import { apiFetch } from "../api/client";
import { ComplaintCard } from "../components/ComplaintCard";
import { EscalationModal } from "../components/EscalationModal";
import { Layout } from "../components/Layout";
import { SUSSurveyPanel } from "../components/SUSSurveyPanel";
import { Alert, FormField, Spinner } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { COMPLAINT_CATEGORIES, DAY_NAMES, MEAL_TYPES } from "../utils/constants";

function StarPicker({ value, onChange }) {
  return (
    <div className="flex items-center gap-1" role="radiogroup" aria-label="Star rating">
      {[1, 2, 3, 4, 5].map((num) => (
        <button
          key={num}
          type="button"
          onClick={() => onChange(num)}
          className="rounded-lg p-1 transition hover:scale-110"
          aria-label={`${num} star${num > 1 ? "s" : ""}`}
        >
          <Star
            className={`h-6 w-6 ${
              num <= value ? "fill-amber-400 text-amber-400" : "text-stone-300"
            }`}
          />
        </button>
      ))}
    </div>
  );
}

export default function ResidentHomePage() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState("menu");
  const [menu, setMenu] = useState(null);
  const [todayRatings, setTodayRatings] = useState({});
  const [complaints, setComplaints] = useState([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState({ type: "", text: "" });
  const [escalationComplaintId, setEscalationComplaintId] = useState(null);

  const [ratingDrafts, setRatingDrafts] = useState({
    breakfast: { stars: 0, comment: "" },
    lunch: { stars: 0, comment: "" },
    snacks: { stars: 0, comment: "" },
    dinner: { stars: 0, comment: "" },
  });
  const [ratingBusyMeal, setRatingBusyMeal] = useState("");

  const [complaintForm, setComplaintForm] = useState({
    category: "hygiene",
    severity: "minor",
    description: "",
  });
  const [complaintBusy, setComplaintBusy] = useState(false);

  const loadData = useCallback(async () => {
    const menuData = await apiFetch("/api/menu");
    setMenu(menuData);

    const [myRatings, myComplaints] = await Promise.all([
      apiFetch(`/api/ratings/mine?menu_date=${menuData.today_date}`),
      apiFetch("/api/complaints"),
    ]);

    const ratingMap = {};
    for (const r of myRatings) ratingMap[r.meal_type] = r;
    setTodayRatings(ratingMap);
    setComplaints(myComplaints);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        await loadData();
      } catch (err) {
        setFeedback({ type: "error", text: err.message });
      } finally {
        setLoading(false);
      }
    })();
  }, [loadData]);

  const getSlotText = (dayIdx, mealKey) =>
    menu?.slots.find((s) => s.day_of_week === dayIdx && s.meal_type === mealKey)
      ?.items_text || "";

  const handleSubmitRating = async (mealKey) => {
    const draft = ratingDrafts[mealKey];
    if (!draft.stars) {
      setFeedback({ type: "error", text: "Please select 1 to 5 stars first." });
      return;
    }
    setRatingBusyMeal(mealKey);
    setFeedback({ type: "", text: "" });
    try {
      const created = await apiFetch("/api/ratings", {
        method: "POST",
        body: {
          menu_date: menu.today_date,
          meal_type: mealKey,
          stars: draft.stars,
          comment: draft.comment.trim() || null,
        },
      });
      setTodayRatings((prev) => ({ ...prev, [mealKey]: created }));
      setFeedback({ type: "success", text: `Thanks! Your ${mealKey} rating was saved.` });
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setRatingBusyMeal("");
    }
  };

  const handleCreateComplaint = async (e) => {
    e.preventDefault();
    setComplaintBusy(true);
    setFeedback({ type: "", text: "" });
    try {
      const created = await apiFetch("/api/complaints", {
        method: "POST",
        body: {
          category: complaintForm.category,
          severity: complaintForm.severity,
          description: complaintForm.description.trim(),
        },
      });
      setComplaints((prev) => [created, ...prev]);
      setComplaintForm({ category: "hygiene", severity: "minor", description: "" });
      setFeedback({
        type: "success",
        text: "Complaint submitted. Only you and your PG owner can see it.",
      });
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setComplaintBusy(false);
    }
  };

  const handleReply = async (complaintId, message) => {
    setFeedback({ type: "", text: "" });
    try {
      const updated = await apiFetch(`/api/complaints/${complaintId}/replies`, {
        method: "POST",
        body: { message },
      });
      setComplaints((prev) => prev.map((c) => (c.id === complaintId ? updated : c)));
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  };

  const handleSendNotice = async (complaintId) => {
    setFeedback({ type: "", text: "" });
    try {
      const escStatus = await apiFetch(
        `/api/complaints/${complaintId}/escalation/notice`,
        { method: "POST" }
      );
      setComplaints((prev) =>
        prev.map((c) => (c.id === complaintId ? { ...c, escalation: escStatus } : c))
      );
      setFeedback({
        type: "success",
        text: "Notice sent to the PG owner. The grace period has started.",
      });
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  };

  const handleTicketSaved = (complaintId, updatedEsc) => {
    setComplaints((prev) =>
      prev.map((c) => (c.id === complaintId ? { ...c, escalation: updatedEsc } : c))
    );
  };

  if (loading) {
    return (
      <Layout>
        <Spinner label="Loading your PG menu and feedback..." />
      </Layout>
    );
  }

  const todayIdx = menu?.today_day_of_week ?? 0;

  return (
    <Layout>
      <div className="space-y-6">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold tracking-tight text-stone-900">
            Hi, {user?.name}
          </h1>
          <p className="text-sm text-stone-500">
            {user?.pg?.name} · Room {user?.room_number}
          </p>
        </div>

        {/* Navigation tabs */}
        <div className="flex flex-wrap gap-2 border-b border-stone-200 pb-3">
          {[
            { key: "menu", label: "Menu & Ratings", icon: CalendarDays },
            {
              key: "complaints",
              label: `My Complaints (${complaints.length})`,
              icon: MessageSquareWarning,
            },
            { key: "sus", label: "SUS Survey", icon: Award },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                onClick={() => {
                  setActiveTab(tab.key);
                  setFeedback({ type: "", text: "" });
                }}
                className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-brand-700 text-white"
                    : "bg-stone-100 text-stone-700 hover:bg-stone-200"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        <Alert variant={feedback.type === "success" ? "success" : "error"}>
          {feedback.text}
        </Alert>

        {activeTab === "menu" && (
          <div className="space-y-6">
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-bold text-stone-900">
                  Today — {DAY_NAMES[todayIdx]}
                </h2>
                <span className="rounded-full bg-brand-100 px-3 py-0.5 text-xs font-semibold text-brand-800">
                  {menu?.today_date}
                </span>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                {MEAL_TYPES.map((meal) => {
                  const text = getSlotText(todayIdx, meal.key);
                  const existing = todayRatings[meal.key];
                  const draft = ratingDrafts[meal.key];

                  return (
                    <div
                      key={meal.key}
                      className="card border-brand-200 bg-brand-50/40 space-y-3"
                    >
                      <div className="flex items-center justify-between">
                        <h3 className="font-bold text-stone-900">{meal.label}</h3>
                        <span className="text-xs text-stone-500">{meal.time}</span>
                      </div>

                      <p className="text-sm text-stone-700">
                        {text || (
                          <span className="italic text-stone-400">
                            Not posted by the owner yet.
                          </span>
                        )}
                      </p>

                      {existing ? (
                        <div className="rounded-xl border border-brand-200 bg-white px-3.5 py-2.5 text-sm">
                          <div className="flex items-center gap-1.5 font-semibold text-brand-800">
                            <span>You rated:</span>
                            <span className="inline-flex">
                              {[1, 2, 3, 4, 5].map((n) => (
                                <Star
                                  key={n}
                                  className={`h-4 w-4 ${
                                    n <= existing.stars
                                      ? "fill-amber-400 text-amber-400"
                                      : "text-stone-200"
                                  }`}
                                />
                              ))}
                            </span>
                          </div>
                          {existing.comment && (
                            <p className="mt-1 text-xs text-stone-600">
                              “{existing.comment}”
                            </p>
                          )}
                        </div>
                      ) : (
                        <div className="space-y-2 rounded-xl border border-stone-200 bg-white p-3">
                          <StarPicker
                            value={draft.stars}
                            onChange={(stars) =>
                              setRatingDrafts((prev) => ({
                                ...prev,
                                [meal.key]: { ...prev[meal.key], stars },
                              }))
                            }
                          />
                          <input
                            type="text"
                            className="input-field py-1.5 text-xs"
                            placeholder="Optional comment (e.g., sambar was watery)"
                            value={draft.comment}
                            onChange={(e) =>
                              setRatingDrafts((prev) => ({
                                ...prev,
                                [meal.key]: {
                                  ...prev[meal.key],
                                  comment: e.target.value,
                                },
                              }))
                            }
                          />
                          <button
                            type="button"
                            disabled={ratingBusyMeal === meal.key || !draft.stars}
                            onClick={() => handleSubmitRating(meal.key)}
                            className="btn-primary w-full py-1.5 text-xs"
                          >
                            {ratingBusyMeal === meal.key
                              ? "Submitting..."
                              : `Rate ${meal.label}`}
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="card space-y-3 overflow-x-auto">
              <h2 className="text-lg font-bold text-stone-900">Weekly Menu</h2>
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead>
                  <tr className="border-b border-stone-200 text-xs uppercase tracking-wide text-stone-500">
                    <th className="py-2 pr-3">Day</th>
                    {MEAL_TYPES.map((m) => (
                      <th key={m.key} className="px-2 py-2">
                        {m.label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100">
                  {DAY_NAMES.map((dayName, dayIdx) => {
                    const isToday = dayIdx === todayIdx;
                    return (
                      <tr
                        key={dayName}
                        className={isToday ? "bg-brand-50 font-medium" : ""}
                      >
                        <td className="whitespace-nowrap py-2.5 pr-3 font-semibold text-stone-900">
                          {dayName}
                          {isToday && (
                            <span className="ml-2 rounded-full bg-brand-700 px-2 py-0.5 text-[10px] font-semibold text-white">
                              Today
                            </span>
                          )}
                        </td>
                        {MEAL_TYPES.map((m) => (
                          <td key={m.key} className="px-2 py-2.5 text-stone-700">
                            {getSlotText(dayIdx, m.key) || (
                              <span className="text-stone-300">—</span>
                            )}
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </section>
          </div>
        )}

        {activeTab === "complaints" && (
          <div className="space-y-6">
            <form onSubmit={handleCreateComplaint} className="card space-y-4">
              <h2 className="text-lg font-bold text-stone-900">Raise a Complaint</h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="Category">
                  <select
                    className="input-field"
                    value={complaintForm.category}
                    onChange={(e) =>
                      setComplaintForm((p) => ({ ...p, category: e.target.value }))
                    }
                  >
                    {COMPLAINT_CATEGORIES.map((c) => (
                      <option key={c.key} value={c.key}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </FormField>
                <FormField label="Severity">
                  <select
                    className="input-field"
                    value={complaintForm.severity}
                    onChange={(e) =>
                      setComplaintForm((p) => ({ ...p, severity: e.target.value }))
                    }
                  >
                    <option value="minor">Minor</option>
                    <option value="serious">Serious</option>
                  </select>
                </FormField>
              </div>
              <FormField
                label="Description"
                hint="Describe what happened clearly (at least 10 characters)."
              >
                <textarea
                  required
                  minLength={10}
                  rows={3}
                  className="input-field"
                  placeholder="e.g., Drinking water area had insects near the tap during dinner."
                  value={complaintForm.description}
                  onChange={(e) =>
                    setComplaintForm((p) => ({ ...p, description: e.target.value }))
                  }
                />
              </FormField>
              <button type="submit" disabled={complaintBusy} className="btn-primary">
                {complaintBusy ? "Submitting..." : "Submit complaint"}
              </button>
            </form>

            <section className="space-y-3">
              <h2 className="text-lg font-bold text-stone-900">Your Complaints</h2>
              {complaints.length === 0 ? (
                <div className="card border-dashed text-center text-sm text-stone-500">
                  You haven’t raised any complaints yet.
                </div>
              ) : (
                <div className="space-y-3">
                  {complaints.map((complaint) => (
                    <ComplaintCard
                      key={complaint.id}
                      complaint={complaint}
                      onReply={handleReply}
                      onSendNotice={handleSendNotice}
                      onOpenEscalation={setEscalationComplaintId}
                    />
                  ))}
                </div>
              )}
            </section>
          </div>
        )}

        {activeTab === "sus" && <SUSSurveyPanel />}
      </div>

      {escalationComplaintId !== null && (
        <EscalationModal
          complaintId={escalationComplaintId}
          isResident
          onClose={() => setEscalationComplaintId(null)}
          onTicketSaved={handleTicketSaved}
        />
      )}
    </Layout>
  );
}
