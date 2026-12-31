/**
 * Escalation modal shown when a hygiene complaint unlocks FSSAI reporting.
 *
 * Clearly communicates:
 * 1. Medical safety first warning.
 * 2. EatGood does NOT file complaints automatically.
 * 3. Copyable report text + downloadable PDF.
 * 4. Step-by-step instructions for FSSAI Food Safety Connect & helpline 1800112100.
 * 5. Input field to save the official ticket number back on the complaint.
 */

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Check,
  Copy,
  Download,
  ExternalLink,
  Phone,
  ShieldAlert,
  X,
} from "lucide-react";
import { apiFetch, apiFetchBlob } from "../api/client";
import { Alert } from "./ui";

export function EscalationModal({ complaintId, isResident = true, onClose, onTicketSaved }) {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [ticket, setTicket] = useState("");
  const [savingTicket, setSavingTicket] = useState(false);
  const [ticketMsg, setTicketMsg] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const data = await apiFetch(`/api/complaints/${complaintId}/escalation/report`);
        setReport(data);
        setTicket(data.escalation_ticket_number || "");
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, [complaintId]);

  const handleCopy = async () => {
    if (!report?.report_text) return;
    try {
      await navigator.clipboard.writeText(report.report_text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setError("Could not copy automatically. Select the text below and copy manually.");
    }
  };

  const handleDownloadPdf = async () => {
    setDownloading(true);
    setError("");
    try {
      const blob = await apiFetchBlob(
        `/api/complaints/${complaintId}/escalation/report.pdf`
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `eatgood-fssai-report-${complaintId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloading(false);
    }
  };

  const handleSaveTicket = async (e) => {
    e.preventDefault();
    if (!ticket.trim()) return;
    setSavingTicket(true);
    setError("");
    setTicketMsg("");
    try {
      const updated = await apiFetch(
        `/api/complaints/${complaintId}/escalation/ticket`,
        { method: "POST", body: { ticket_number: ticket.trim() } }
      );
      setTicketMsg(`Ticket ${updated.escalation_ticket_number} saved on this complaint.`);
      onTicketSaved?.(complaintId, updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingTicket(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/60 p-4 backdrop-blur-sm">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl space-y-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-rose-100 text-rose-700">
              <ShieldAlert className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-lg font-bold text-stone-900">
                Escalate to Food Safety Authority
              </h2>
              <p className="text-xs text-stone-500">
                Pre-filled FSSAI grievance report for Complaint #{complaintId}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-stone-500 hover:bg-stone-100"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Medical safety warning */}
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
          <p>
            <strong className="font-semibold">Medical help first:</strong> If you or any
            resident has food-poisoning symptoms (vomiting, fever, severe stomach pain,
            diarrhoea), please visit a doctor or emergency clinic immediately before filing.
          </p>
        </div>

        <Alert>{error}</Alert>
        {ticketMsg && <Alert variant="success">{ticketMsg}</Alert>}

        {loading ? (
          <p className="py-6 text-center text-sm text-stone-500">Preparing report...</p>
        ) : report ? (
          <>
            {/* Filing instructions (explicitly no auto-filing) */}
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950 space-y-2">
              <p className="font-semibold">How to file (manual submission)</p>
              <p className="text-xs text-amber-900">{report.disclaimer}</p>
              <div className="flex flex-wrap gap-2 pt-1">
                <a
                  href={report.fssai_portal_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-brand-800 shadow-sm hover:bg-stone-50"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  <span>Open FSSAI Food Safety Connect</span>
                </a>
                <a
                  href={`tel:${report.fssai_helpline}`}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-stone-800 shadow-sm hover:bg-stone-50"
                >
                  <Phone className="h-3.5 w-3.5" />
                  <span>Helpline: {report.fssai_helpline}</span>
                </a>
              </div>
            </div>

            {/* Action buttons */}
            <div className="flex flex-wrap gap-2">
              <button onClick={handleCopy} className="btn-secondary">
                {copied ? <Check className="h-4 w-4 text-brand-700" /> : <Copy className="h-4 w-4" />}
                <span>{copied ? "Copied!" : "Copy report text"}</span>
              </button>
              <button
                onClick={handleDownloadPdf}
                disabled={downloading}
                className="btn-primary"
              >
                <Download className="h-4 w-4" />
                <span>{downloading ? "Downloading..." : "Download PDF"}</span>
              </button>
            </div>

            {/* Copyable report preview */}
            <textarea
              readOnly
              rows={10}
              className="w-full rounded-xl border border-stone-200 bg-stone-50 p-3 font-mono text-xs text-stone-800 focus:outline-none"
              value={report.report_text}
            />

            {/* Record official ticket number */}
            {isResident && (
              <form
                onSubmit={handleSaveTicket}
                className="rounded-xl border border-stone-200 bg-stone-50 p-4 space-y-2.5"
              >
                <p className="text-sm font-semibold text-stone-900">
                  Already filed on FSSAI? Save your ticket number
                </p>
                <div className="flex flex-col gap-2 sm:flex-row">
                  <input
                    type="text"
                    required
                    minLength={3}
                    className="input-field flex-1 bg-white"
                    placeholder="e.g., FSSAI-2026-123456"
                    value={ticket}
                    onChange={(e) => setTicket(e.target.value)}
                  />
                  <button
                    type="submit"
                    disabled={savingTicket}
                    className="btn-primary shrink-0"
                  >
                    {savingTicket ? "Saving..." : "Save ticket #"}
                  </button>
                </div>
              </form>
            )}
          </>
        ) : null}
      </div>
    </div>
  );
}
