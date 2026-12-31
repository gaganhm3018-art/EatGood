import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Alert, BrandLogo, FormField } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export default function ResidentSignupPage() {
  const { signupResident } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    name: "",
    room_number: "",
    phone: "",
    email: "",
    password: "",
    pg_code: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const update = (field) => (e) =>
    setForm((prev) => ({ ...prev, [field]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await signupResident({
        name: form.name.trim(),
        room_number: form.room_number.trim(),
        phone: form.phone.trim(),
        email: form.email.trim(),
        password: form.password,
        pg_code: form.pg_code.trim().toUpperCase(),
      });
      // New residents always start as 'pending' -> redirect to Status Screen
      navigate("/status");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-10">
      <div className="w-full max-w-lg space-y-6">
        <div className="flex flex-col items-center text-center">
          <BrandLogo />
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-stone-900">
            Join your PG mess
          </h1>
          <p className="mt-1 text-sm text-stone-500">
            Enter the PG code shared by your owner. Your account activates once approved.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="card space-y-4">
          <Alert>{error}</Alert>

          <FormField
            label="PG Join Code"
            hint="Ask your mess owner for a code like EG-7K3M9P."
          >
            <input
              type="text"
              required
              className="input-field font-mono uppercase tracking-wider"
              placeholder="EG-XXXXXX"
              value={form.pg_code}
              onChange={update("pg_code")}
            />
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Full name">
              <input
                type="text"
                required
                className="input-field"
                placeholder="Ananya Rao"
                value={form.name}
                onChange={update("name")}
              />
            </FormField>
            <FormField label="Room number">
              <input
                type="text"
                required
                className="input-field"
                placeholder="204"
                value={form.room_number}
                onChange={update("room_number")}
              />
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Phone number">
              <input
                type="tel"
                required
                className="input-field"
                placeholder="9123456780"
                value={form.phone}
                onChange={update("phone")}
              />
            </FormField>
            <FormField label="Email address">
              <input
                type="email"
                required
                className="input-field"
                placeholder="ananya@student.edu"
                value={form.email}
                onChange={update("email")}
              />
            </FormField>
          </div>

          <FormField label="Password" hint="Minimum 8 characters">
            <input
              type="password"
              required
              minLength={8}
              className="input-field"
              placeholder="••••••••"
              value={form.password}
              onChange={update("password")}
            />
          </FormField>

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? "Submitting request..." : "Request access"}
          </button>

          <p className="text-center text-sm text-stone-500">
            Already have an account?{" "}
            <Link to="/login" className="font-semibold text-brand-700 hover:underline">
              Sign in
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
