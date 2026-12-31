/**
 * Built-in System Usability Scale (SUS) 10-question survey for residents.
 * Automatically calculates and displays the score (0–100) and usability grade.
 */

import { useEffect, useState } from "react";
import { Award, CheckCircle2 } from "lucide-react";
import { apiFetch } from "../api/client";
import { Alert, Spinner } from "./ui";

export function SUSSurveyPanel() {
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState(Array(10).fill(0));
  const [submitted, setSubmitted] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const [qData, mine] = await Promise.all([
          apiFetch("/api/sus/questions"),
          apiFetch("/api/sus/mine"),
        ]);
        setQuestions(qData.questions);
        if (mine) setSubmitted(mine);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const handleSelect = (idx, val) => {
    setAnswers((prev) => {
      const next = [...prev];
      next[idx] = val;
      return next;
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (answers.some((v) => v < 1 || v > 5)) {
      setError("Please answer all 10 questions before submitting.");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const result = await apiFetch("/api/sus", {
        method: "POST",
        body: { answers },
      });
      setSubmitted(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <Spinner label="Loading SUS survey..." />;

  if (submitted) {
    return (
      <section className="card space-y-4 text-center py-8">
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-100 text-brand-700">
          <Award className="h-7 w-7" />
        </span>
        <div className="space-y-1">
          <p className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-brand-700">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Survey submitted
          </p>
          <h2 className="text-3xl font-bold text-stone-900">
            {submitted.score} <span className="text-lg font-medium text-stone-400">/ 100</span>
          </h2>
          <p className="text-sm font-medium text-brand-800">
            Usability Grade: {submitted.grade}
          </p>
          <p className="mx-auto max-w-md pt-2 text-xs text-stone-500">
            Thank you for helping evaluate EatGood! Your score contributes anonymously
            to the owner’s project impact metrics.
          </p>
        </div>
      </section>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="card space-y-5">
      <div>
        <h2 className="text-lg font-bold text-stone-900">
          System Usability Scale (SUS) Survey
        </h2>
        <p className="mt-1 text-xs text-stone-500">
          Rate each statement from 1 (Strongly Disagree) to 5 (Strongly Agree). Takes under 2 minutes.
        </p>
      </div>

      <Alert>{error}</Alert>

      <div className="space-y-4">
        {questions.map((q, idx) => (
          <div
            key={q.id}
            className="rounded-xl border border-stone-200 bg-stone-50/50 p-4 space-y-2.5"
          >
            <p className="text-sm font-medium text-stone-900">
              {q.id}. {q.text}
            </p>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] text-stone-500">Strongly Disagree</span>
              <div className="flex items-center gap-2">
                {[1, 2, 3, 4, 5].map((val) => {
                  const selected = answers[idx] === val;
                  return (
                    <button
                      key={val}
                      type="button"
                      onClick={() => handleSelect(idx, val)}
                      className={`h-9 w-9 rounded-lg border text-sm font-semibold transition ${
                        selected
                          ? "border-brand-700 bg-brand-700 text-white"
                          : "border-stone-300 bg-white text-stone-700 hover:bg-stone-100"
                      }`}
                    >
                      {val}
                    </button>
                  );
                })}
              </div>
              <span className="text-[11px] text-stone-500">Strongly Agree</span>
            </div>
          </div>
        ))}
      </div>

      <button type="submit" disabled={submitting} className="btn-primary w-full sm:w-auto">
        {submitting ? "Calculating score..." : "Submit SUS survey"}
      </button>
    </form>
  );
}
