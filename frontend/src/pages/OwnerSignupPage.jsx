import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Alert, BrandLogo, FormField } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export default function OwnerSignupPage() {
  const { signupOwner } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    name: "",
    email: "",
    phone: "",
    password: "",
    pg_name: "",
    pg_address: "",
    join_code_expires_in_days: "",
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
      await signupOwner({
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        password: form.password,
        pg_name: form.pg_name.trim(),
        pg_address: form.pg_address.trim(),
        join_code_expires_in_days: form.join_code_expires_in_days
          ? Number(form.join_code_expires_in_days)
          : null,
      });
      navigate("/owner");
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
            Register your PG
          </h1>
          <p className="mt-1 text-sm text-stone-500">
            Create an owner account and get a unique join code for your residents.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="card space-y-4">
          <Alert>{error}</Alert>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Your full name">
              <input
                type="text"
                required
                className="input-field"
                placeholder="Ramesh Kumar"
                value={form.name}
                onChange={update("name")}
              />
            </FormField>
            <FormField label="Phone number">
              <input
                type="tel"
                required
                className="input-field"
                placeholder="9876543210"
                value={form.phone}
                onChange={update("phone")}
              />
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Email address">
              <input
                type="email"
                required
                className="input-field"
                placeholder="owner@pg.com"
                value={form.email}
                onChange={update("email")}
              />
            </FormField>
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
          </div>

          <hr className="border-stone-200" />

          <FormField label="PG / Hostel name">
            <input
              type="text"
              required
              className="input-field"
              placeholder="Sri Sai Men's & Women's PG"
              value={form.pg_name}
              onChange={update("pg_name")}
            />
          </FormField>

          <FormField label="Full PG address">
            <textarea
              required
              rows={2}
              className="input-field"
              placeholder="12th Main, BTM Layout 2nd Stage, Bengaluru 560076"
              value={form.pg_address}
              onChange={update("pg_address")}
            />
          </FormField>

          <FormField
            label="Join code expiry (optional)"
            hint="Leave blank if you want the code to stay valid until you regenerate it."
          >
            <select
              className="input-field"
              value={form.join_code_expires_in_days}
              onChange={update("join_code_expires_in_days")}
            >
              <option value="">No expiry</option>
              <option value="1">1 day</option>
              <option value="7">7 days</option>
              <option value="30">30 days</option>
              <option value="90">90 days</option>
            </select>
          </FormField>

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? "Creating PG..." : "Create owner account"}
          </button>

          <p className="text-center text-sm text-stone-500">
            Already registered?{" "}
            <Link to="/login" className="font-semibold text-brand-700 hover:underline">
              Sign in
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
