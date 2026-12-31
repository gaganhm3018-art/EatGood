/**
 * Reusable card showing a single complaint, its severity/status badges,
 * timestamp metadata, hygiene escalation controls & ticket number, and reply thread.
 */

import { useState } from "react";
import {
  AlertTriangle,
  Bell,
  Clock,
  FileText,
  MessageSquare,
  Send,
  ShieldAlert,
} from "lucide-react";
import {
  CATEGORY_LABEL,
  COMPLAINT_STATUSES,
  formatDateTime,
} from "../utils/constants";

const STATUS_STYLE = {
  open: "bg-amber-100 text-amber-800",
  in_progress: "bg-sky-100 text-sky-800",
  resolved: "bg-brand-100 text-brand-800",
};

const STATUS_TEXT = {
  open: "Open",
  in_progress: "In Progress",
  resolved: "Resolved",
};

export function ComplaintCard({
  complaint,
  isOwner = false,
  onStatusChange,
  onReply,
  onSendNotice,
  onOpenEscalation,
}) {
  const [replyText, setReplyText] = useState("");
  const [showThread, setShowThread] = useState(complaint.replies.length > 0);
  const [busy, setBusy] = useState(false);

  const esc = complaint.escalation;

  const handleReplySubmit = async (e) => {
    e.preventDefault();
    const msg = replyText.trim();
    if (!msg) return;
    setBusy(true);
    try {
      await onReply(complaint.id, msg);
      setReplyText("");
      setShowThread(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="card space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-xs font-semibold text-stone-700">
              {CATEGORY_LABEL[complaint.category] || complaint.category}
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                complaint.severity === "serious"
                  ? "bg-rose-100 text-rose-800"
                  : "bg-stone-100 text-stone-600"
              }`}
            >
              {complaint.severity === "serious" ? "Serious" : "Minor"}
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                STATUS_STYLE[complaint.status] || "bg-stone-100 text-stone-700"
              }`}
            >
              {STATUS_TEXT[complaint.status] || complaint.status}
            </span>
            {esc?.escalation_ticket_number && (
              <span className="rounded-full bg-rose-600 px-2.5 py-0.5 text-xs font-semibold text-white">
                FSSAI Ticket: {esc.escalation_ticket_number}
              </span>
            )}
          </div>
          <p className="text-xs text-stone-500">
            #{complaint.id}
            {isOwner && (
              <>
                {" "}
                · {complaint.resident_name} (Room {complaint.room_number || "—"})
              </>
            )}{" "}
            · Raised {formatDateTime(complaint.created_at)}
            {complaint.resolved_at && (
              <> · Resolved {formatDateTime(complaint.resolved_at)}</>
            )}
          </p>
        </div>

        {isOwner && onStatusChange && (
          <select
            className="input-field w-auto py-1.5 text-xs font-medium"
            value={complaint.status}
            onChange={(e) => onStatusChange(complaint.id, e.target.value)}
          >
            {COMPLAINT_STATUSES.map((s) => (
              <option key={s.key} value={s.key}>
                {s.label}
              </option>
            ))}
          </select>
        )}
      </div>

      <p className="text-sm leading-relaxed text-stone-800">
        {complaint.description}
      </p>

      {/* Hygiene Escalation Banner & Controls */}
      {esc && esc.eligible && (
        <div
          className={`rounded-xl border p-3.5 text-xs space-y-2 ${
            esc.stage === "ready_to_escalate" || esc.stage === "escalated"
              ? "border-rose-200 bg-rose-50 text-rose-950"
              : "border-amber-200 bg-amber-50 text-amber-950"
          }`}
        >
          <div className="flex items-start gap-2">
            {esc.stage === "grace_period" ? (
              <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            ) : (
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
            )}
            <div className="space-y-1">
              <p className="font-semibold">
                {esc.stage === "ready_for_notice" &&
                  (isOwner
                    ? "Eligible for food safety escalation — please resolve promptly."
                    : "This hygiene complaint qualifies for escalation.")}
                {esc.stage === "grace_period" &&
                  `Owner notice sent · Grace period active (${esc.grace_period_remaining_hours}h remaining)`}
                {esc.stage === "ready_to_escalate" &&
                  (isOwner
                    ? "Grace period ended — resident can now generate an FSSAI escalation report."
                    : "Grace period ended — Escalation to Food Safety Authority is unlocked.")}
                {esc.stage === "escalated" &&
                  "Escalation report generated for manual FSSAI filing."}
              </p>
              <ul className="list-disc pl-4 space-y-0.5 text-[11px] opacity-90">
                {esc.reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            {!isOwner && esc.can_send_notice && onSendNotice && (
              <button
                type="button"
                onClick={() => onSendNotice(complaint.id)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
              >
                <Bell className="h-3.5 w-3.5" />
                <span>Send Notice to Owner</span>
              </button>
            )}

            {esc.can_generate_report && onOpenEscalation && (
              <button
                type="button"
                onClick={() => onOpenEscalation(complaint.id)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
              >
                <FileText className="h-3.5 w-3.5" />
                <span>
                  {isOwner
                    ? "View Escalation Report"
                    : esc.escalation_ticket_number
                    ? "View Report / Ticket"
                    : "Escalate to Food Safety Authority"}
                </span>
              </button>
            )}
          </div>

          {!isOwner && (
            <p className="flex items-start gap-1.5 pt-1 text-[11px] text-rose-800">
              <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
              <span>If anyone has food-poisoning symptoms, seek medical help first.</span>
            </p>
          )}
        </div>
      )}

      {/* Replies */}
      <div className="border-t border-stone-100 pt-2.5">
        <button
          type="button"
          onClick={() => setShowThread((v) => !v)}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline"
        >
          <MessageSquare className="h-3.5 w-3.5" />
          <span>
            {complaint.replies.length === 0
              ? "Add a reply"
              : `${complaint.replies.length} ${
                  complaint.replies.length === 1 ? "reply" : "replies"
                }`}
          </span>
        </button>

        {showThread && (
          <div className="mt-3 space-y-2.5">
            {complaint.replies.map((reply) => (
              <div
                key={reply.id}
                className={`rounded-xl px-3.5 py-2.5 text-sm ${
                  reply.author_role === "owner"
                    ? "bg-brand-50 text-brand-950"
                    : "bg-stone-50 text-stone-800"
                }`}
              >
                <div className="mb-1 flex items-center justify-between text-xs text-stone-500">
                  <span className="font-semibold text-stone-700">
                    {reply.author_name}{" "}
                    <span className="font-normal">
                      ({reply.author_role === "owner" ? "Owner" : "Resident"})
                    </span>
                  </span>
                  <span>{formatDateTime(reply.created_at)}</span>
                </div>
                <p>{reply.message}</p>
              </div>
            ))}

            <form onSubmit={handleReplySubmit} className="flex gap-2">
              <input
                type="text"
                className="input-field py-2 text-sm"
                placeholder={
                  isOwner ? "Reply to this complaint..." : "Add a follow-up note..."
                }
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
              />
              <button
                type="submit"
                disabled={busy || !replyText.trim()}
                className="btn-primary shrink-0 px-3.5 py-2"
              >
                <Send className="h-4 w-4" />
              </button>
            </form>
          </div>
        )}
      </div>
    </article>
  );
}
