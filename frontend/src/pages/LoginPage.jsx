import { useEffect, useState } from "react";
import { RotateCcw, Sparkles } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { apiFetch } from "../api/client";
import { Alert, BrandLogo, FormField } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login, sessionMessage, clearSessionMessage } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Demo mode info (fetched from backend so it's hidden when DEMO_MODE=false)
  const [demo, setDemo] = useState(null);
  const [resetting, setResetting] = useState(false);

  useEffect(() => {
    apiFetch("/api/demo/status", { token: null })
      .then((res) => setDemo(res))
      .catch((err) => {
        setDemo(null);
        setError(err.message);
      });
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    clearSessionMessage();
    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      if (user.status !== "active") {
        navigate("/status");
      } else {
        navigate(user.role === "owner" ? "/owner" : "/resident");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const fillAccount = (acct) => {
    setEmail(acct.email);
    setPassword(acct.password);
    setError("");
    clearSessionMessage();
  };

  const handleResetDemo = async () => {
    if (!window.confirm("Reset all demo data back to the default sample PG?")) {
      return;
    }
    setResetting(true);
    setError("");
    setInfo("");
    clearSessionMessage();
    try {
      const res = await apiFetch("/api/demo/reset", { method: "POST", token: null });
      setInfo(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-10">
      <div className="w-full max-w-md space-y-5">
        <div className="flex flex-col items-center text-center">
          <BrandLogo />
          <h1 className="mt-5 text-2xl font-bold tracking-tight text-stone-900">
            Welcome back
          </h1>
          <p className="mt-1 text-sm text-stone-500">
            Honest meal feedback and safer kitchens for your PG.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="card space-y-4">
          <Alert>{error || sessionMessage}</Alert>
          <Alert variant="success">{info}</Alert>

          <FormField label="Email address">
            <input
              type="email"
              required
              autoComplete="email"
              className="input-field"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </FormField>

          <FormField label="Password">
            <input
              type="password"
              required
              autoComplete="current-password"
              className="input-field"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </FormField>

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        {/* Demo Mode Card (only visible when backend DEMO_MODE=true) */}
        {demo?.demo_mode && (
          <div className="card border-brand-200 bg-brand-50/60 space-y-3">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-brand-800">
                <Sparkles className="h-3.5 w-3.5" />
                Demo Mode Accounts
              </span>
              <span className="rounded-full bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-brand-800">
                Code: {demo.pg_code}
              </span>
            </div>

            <div className="grid gap-2 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => fillAccount(demo.owner)}
                className="rounded-xl border border-brand-200 bg-white p-2.5 text-left text-xs hover:bg-brand-50 transition"
              >
                <p className="font-bold text-stone-900">Owner Demo</p>
                <p className="truncate font-mono text-[11px] text-stone-600">
                  {demo.owner.email}
                </p>
                <p className="font-mono text-[11px] text-stone-500">
                  {demo.owner.password}
                </p>
              </button>
              <button
                type="button"
                onClick={() => fillAccount(demo.resident)}
                className="rounded-xl border border-brand-200 bg-white p-2.5 text-left text-xs hover:bg-brand-50 transition"
              >
                <p className="font-bold text-stone-900">Resident Demo</p>
                <p className="truncate font-mono text-[11px] text-stone-600">
                  {demo.resident.email}
                </p>
                <p className="font-mono text-[11px] text-stone-500">
                  {demo.resident.password}
                </p>
              </button>
            </div>

            <button
              type="button"
              onClick={handleResetDemo}
              disabled={resetting}
              className="btn-secondary w-full py-1.5 text-xs"
            >
              <RotateCcw className={`h-3.5 w-3.5 ${resetting ? "animate-spin" : ""}`} />
              <span>{resetting ? "Resetting..." : "Reset demo data"}</span>
            </button>
          </div>
        )}

        <div className="card space-y-2 text-center text-sm text-stone-600">
          <p className="font-medium text-stone-800">New to EatGood?</p>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Link to="/signup/resident" className="btn-secondary flex-1">
              Join as Resident
            </Link>
            <Link to="/signup/owner" className="btn-secondary flex-1">
              Register as Owner
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
