/**
 * Owner Impact Page (VTU project evaluation metrics):
 * 1. Weekly active residents out of total approved residents
 * 2. Average complaint resolution time
 * 3. Average SUS usability score
 */

import { useEffect, useState } from "react";
import { Activity, Award, Clock, Users } from "lucide-react";
import { apiFetch } from "../api/client";
import { Alert, Spinner } from "./ui";

export function OwnerImpactPanel() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const res = await apiFetch("/api/owner/impact");
        setData(res);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <Spinner label="Loading impact metrics..." />;
  if (error) return <Alert>{error}</Alert>;
  if (!data) return null;

  const susBench =
    data.avg_sus_score == null
      ? "No responses yet"
      : data.avg_sus_score >= 85
      ? "Excellent (≥ 85)"
      : data.avg_sus_score >= 70
      ? "Good (≥ 70)"
      : data.avg_sus_score >= 50
      ? "OK (50–69)"
      : "Needs Improvement (< 50)";

  return (
    <div className="space-y-6">
      <div className="card bg-brand-900 text-white space-y-1.5">
        <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-brand-200">
          <Activity className="h-3.5 w-3.5" />
          Project Evaluation Metrics
        </div>
        <h2 className="text-xl font-bold">EatGood Impact Summary</h2>
        <p className="text-sm text-brand-100">
          Measured directly from live PG participation, complaint turnaround, and
          resident usability feedback.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {/* Metric 1: Weekly active residents */}
        <div className="card space-y-3">
          <div className="flex items-center gap-2 text-brand-700">
            <Users className="h-5 w-5" />
            <h3 className="text-sm font-bold text-stone-900">
              Weekly Active Residents
            </h3>
          </div>
          <p className="text-3xl font-bold text-stone-900">
            {data.weekly_active_residents}{" "}
            <span className="text-lg font-medium text-stone-400">
              / {data.total_approved_residents}
            </span>
          </p>
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-stone-100">
            <div
              className="h-full rounded-full bg-brand-700 transition-all"
              style={{ width: `${Math.min(100, data.weekly_active_percent)}%` }}
            />
          </div>
          <p className="text-xs text-stone-500">
            <strong>{data.weekly_active_percent}%</strong> engaged this week across{" "}
            {data.ratings_last_7_days} meal ratings, complaints, or surveys.
          </p>
        </div>

        {/* Metric 2: Average resolution time */}
        <div className="card space-y-3">
          <div className="flex items-center gap-2 text-sky-700">
            <Clock className="h-5 w-5" />
            <h3 className="text-sm font-bold text-stone-900">
              Avg Complaint Resolution
            </h3>
          </div>
          <p className="text-3xl font-bold text-stone-900">
            {data.avg_resolution_hours != null
              ? `${data.avg_resolution_hours} hrs`
              : "—"}
          </p>
          <p className="text-xs text-stone-500">
            <strong>{data.resolved_complaints_count}</strong> of{" "}
            <strong>{data.total_complaints_count}</strong> total complaints resolved.
          </p>
        </div>

        {/* Metric 3: SUS score */}
        <div className="card space-y-3">
          <div className="flex items-center gap-2 text-amber-700">
            <Award className="h-5 w-5" />
            <h3 className="text-sm font-bold text-stone-900">
              Average SUS Score
            </h3>
          </div>
          <p className="text-3xl font-bold text-stone-900">
            {data.avg_sus_score != null ? data.avg_sus_score : "—"}{" "}
            <span className="text-lg font-medium text-stone-400">/ 100</span>
          </p>
          <p className="text-xs text-stone-500">
            {susBench} · Based on <strong>{data.sus_response_count}</strong> resident{" "}
            {data.sus_response_count === 1 ? "response" : "responses"}.
          </p>
        </div>
      </div>

      <div className="card bg-stone-50 text-xs text-stone-600 space-y-1">
        <p className="font-semibold text-stone-800">How these metrics are calculated</p>
        <p>
          • <strong>Weekly Active Residents:</strong> Distinct approved residents who
          rated a meal, raised/replied to a complaint, or submitted the SUS survey in
          the last 7 days.
        </p>
        <p>
          • <strong>Resolution Time:</strong> Average hours from complaint creation
          to status becoming <em>Resolved</em>.
        </p>
        <p>
          • <strong>SUS Score:</strong> Standard Brooke (1996) 10-question formula
          (68 is the industry usability average).
        </p>
      </div>
    </div>
  );
}
