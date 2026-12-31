/**
 * Owner Analytics Dashboard built with Recharts:
 * - KPI cards (Overall Rating, Open Complaints, Avg Resolution Time, Pending Approvals, Avg SUS)
 * - 14-day Rating Trend LineChart
 * - Average Rating per Meal BarChart
 * - Rating Distribution (1–5 stars) BarChart
 */

import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Award, Clock, MessageSquareWarning, Star, UserCheck } from "lucide-react";
import { apiFetch } from "../api/client";
import { Alert, Spinner } from "./ui";

const MEAL_LABEL = {
  breakfast: "Breakfast",
  lunch: "Lunch",
  snacks: "Snacks",
  dinner: "Dinner",
};

function KPICard({ icon: Icon, label, value, sub, tone = "brand" }) {
  const toneStyles = {
    brand: "bg-brand-50 text-brand-700",
    amber: "bg-amber-50 text-amber-700",
    rose: "bg-rose-50 text-rose-700",
    sky: "bg-sky-50 text-sky-700",
  };
  return (
    <div className="card flex items-start gap-3">
      <span
        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
          toneStyles[tone] || toneStyles.brand
        }`}
      >
        <Icon className="h-5 w-5" />
      </span>
      <div>
        <p className="text-xs font-medium text-stone-500">{label}</p>
        <p className="text-2xl font-bold tracking-tight text-stone-900">{value}</p>
        {sub && <p className="text-[11px] text-stone-500">{sub}</p>}
      </div>
    </div>
  );
}

export function OwnerDashboardPanel() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const res = await apiFetch("/api/owner/dashboard");
        setData(res);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <Spinner label="Loading analytics..." />;
  if (error) return <Alert>{error}</Alert>;
  if (!data) return null;

  const mealData = data.avg_rating_per_meal.map((m) => ({
    meal: MEAL_LABEL[m.meal_type] || m.meal_type,
    avg: m.avg_rating ?? 0,
    count: m.count,
  }));

  const distData = data.rating_distribution.map((d) => ({
    label: `${d.stars}★`,
    count: d.count,
  }));

  return (
    <div className="space-y-6">
      {/* KPI grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KPICard
          icon={Star}
          label="Avg Meal Rating"
          value={data.overall_avg_rating != null ? `${data.overall_avg_rating}★` : "—"}
          sub={`${data.total_ratings} ratings`}
          tone="amber"
        />
        <KPICard
          icon={MessageSquareWarning}
          label="Open Complaints"
          value={data.open_complaints}
          sub={`${data.in_progress_complaints} in progress`}
          tone="rose"
        />
        <KPICard
          icon={Clock}
          label="Avg Resolution"
          value={
            data.avg_resolution_hours != null ? `${data.avg_resolution_hours}h` : "—"
          }
          sub={`${data.resolved_complaints} resolved`}
          tone="sky"
        />
        <KPICard
          icon={UserCheck}
          label="Pending Approvals"
          value={data.pending_approvals}
          sub="Awaiting review"
          tone="amber"
        />
        <KPICard
          icon={Award}
          label="Avg SUS Score"
          value={data.avg_sus_score != null ? `${data.avg_sus_score}` : "—"}
          sub={`${data.sus_response_count} responses`}
          tone="brand"
        />
      </div>

      {/* 14-day trend line chart */}
      <section className="card space-y-3">
        <div>
          <h2 className="text-base font-bold text-stone-900">14-Day Rating Trend</h2>
          <p className="text-xs text-stone-500">
            Daily average star rating across all meals.
          </p>
        </div>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data.trend_14_days}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e0" />
              <XAxis dataKey="label" tick={{ fontSize: 11 }} stroke="#78716c" />
              <YAxis domain={[1, 5]} tick={{ fontSize: 11 }} stroke="#78716c" />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="avg_rating"
                name="Avg Rating"
                stroke="#15803d"
                strokeWidth={2.5}
                dot={{ r: 3.5, fill: "#15803d" }}
                connectNulls
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Meal averages + rating distribution */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card space-y-3">
          <div>
            <h2 className="text-base font-bold text-stone-900">
              Average Rating per Meal
            </h2>
            <p className="text-xs text-stone-500">
              Spot which meal slot needs the most attention.
            </p>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={mealData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e0" />
                <XAxis dataKey="meal" tick={{ fontSize: 12 }} stroke="#78716c" />
                <YAxis domain={[0, 5]} tick={{ fontSize: 11 }} stroke="#78716c" />
                <Tooltip />
                <Bar
                  dataKey="avg"
                  name="Avg Stars"
                  fill="#16a34a"
                  radius={[8, 8, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="card space-y-3">
          <div>
            <h2 className="text-base font-bold text-stone-900">
              Rating Distribution
            </h2>
            <p className="text-xs text-stone-500">
              Breakdown of all 1–5 star ratings submitted.
            </p>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={distData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e0" />
                <XAxis dataKey="label" tick={{ fontSize: 12 }} stroke="#78716c" />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} stroke="#78716c" />
                <Tooltip />
                <Bar
                  dataKey="count"
                  name="Ratings"
                  fill="#d97706"
                  radius={[8, 8, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>
    </div>
  );
}
