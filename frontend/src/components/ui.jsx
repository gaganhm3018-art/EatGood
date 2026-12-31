/**
 * Small reusable UI primitives used across EatGood pages.
 */

import { AlertCircle, CheckCircle2, Loader2, UtensilsCrossed } from "lucide-react";

export function BrandLogo({ compact = false }) {
  return (
    <div className="inline-flex items-center gap-2.5">
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-700 text-white shadow-sm">
        <UtensilsCrossed className="h-5 w-5" />
      </span>
      <div className="leading-tight">
        <span className="block text-base font-bold tracking-tight text-stone-900">
          Eat<span className="text-brand-700">Good</span>
        </span>
        {!compact && (
          <span className="block text-[11px] font-medium text-stone-500">
            PG Mess Feedback
          </span>
        )}
      </div>
    </div>
  );
}

export function Spinner({ label = "Loading..." }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-stone-500">
      <Loader2 className="h-4 w-4 animate-spin text-brand-700" />
      <span>{label}</span>
    </div>
  );
}

export function Alert({ variant = "error", children }) {
  if (!children) return null;
  const styles =
    variant === "success"
      ? "border-brand-200 bg-brand-50 text-brand-900"
      : "border-rose-200 bg-rose-50 text-rose-800";
  const Icon = variant === "success" ? CheckCircle2 : AlertCircle;

  return (
    <div className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-sm ${styles}`}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{children}</span>
    </div>
  );
}

export function StatusBadge({ status }) {
  const map = {
    active: "bg-brand-100 text-brand-800",
    pending: "bg-amber-100 text-amber-800",
    rejected: "bg-rose-100 text-rose-800",
    removed: "bg-stone-200 text-stone-700",
  };
  const label = status ? status.charAt(0).toUpperCase() + status.slice(1) : "";
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
        map[status] || "bg-stone-100 text-stone-700"
      }`}
    >
      {label}
    </span>
  );
}

export function FormField({ label, hint, children }) {
  return (
    <label className="block space-y-1.5">
      <span className="text-sm font-medium text-stone-700">{label}</span>
      {children}
      {hint && <span className="block text-xs text-stone-500">{hint}</span>}
    </label>
  );
}
