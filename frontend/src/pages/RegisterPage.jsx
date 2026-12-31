import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import Alert from "../components/Alert";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import { errorMessage } from "../lib/api";

export default function RegisterPage() {
  const { isUserAuthenticated, userRegister } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", phone: "", password: "" });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (isUserAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (form.name.trim().length < 2) {
      setError("Name must be at least 2 characters.");
      return;
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email.trim())) {
      setError("Enter a valid email address.");
      return;
    }
    if (form.password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setSubmitting(true);
    try {
      await userRegister({
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        password: form.password,
      });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(errorMessage(err, "Registration failed. Please try again."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <Navbar showSearch={false} />
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="grid w-full max-w-4xl overflow-hidden rounded-3xl bg-white shadow-soft ring-1 ring-slate-200/80 md:grid-cols-2">
          <div className="hidden flex-col justify-between bg-gradient-to-br from-[#1b1040] via-[#3b1d84] to-[#6d28d9] p-8 text-white md:flex">
            <div>
              <span className="inline-flex rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-semibold">
                Free Forever
              </span>
              <h2 className="mt-5 text-3xl font-extrabold leading-tight">
                Shop smarter across 4 marketplaces.
              </h2>
              <p className="mt-3 text-sm leading-6 text-violet-100/90">
                Create your shopper account in seconds to unlock wishlists, automated target price alerts, and your notification centre.
              </p>
            </div>
            <div className="rounded-2xl border border-white/15 bg-white/10 p-4 text-xs leading-5 text-violet-100">
              Your credentials are securely hashed, and you can reset your password anytime via a single-use email link.
            </div>
          </div>

          <div className="p-8 sm:p-10">
            <span className="badge-brand">Free Shopper Account</span>
            <h1 className="mt-3 text-2xl font-bold text-slate-900">Create your PricePilot AI account</h1>
            <p className="mt-1 text-sm text-slate-500">
              Track price drops, save favorite products, and manage alerts.
            </p>

            <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
              <Alert type="error" message={error} onClose={() => setError("")} />
              <div>
                <label htmlFor="reg-name" className="label">Full name</label>
                <input
                  id="reg-name"
                  autoComplete="name"
                  placeholder="Your full name"
                  className="input"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  disabled={submitting}
                />
              </div>
              <div>
                <label htmlFor="reg-email" className="label">Email address</label>
                <input
                  id="reg-email"
                  type="email"
                  autoComplete="email"
                  placeholder="you@example.com"
                  className="input"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  disabled={submitting}
                />
              </div>
              <div>
                <label htmlFor="reg-phone" className="label">Phone number (optional)</label>
                <input
                  id="reg-phone"
                  type="tel"
                  autoComplete="tel"
                  placeholder="e.g. 9876543210"
                  className="input"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  disabled={submitting}
                />
              </div>
              <div>
                <label htmlFor="reg-password" className="label">Password (min 8 characters)</label>
                <div className="relative">
                  <input
                    id="reg-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    placeholder="At least 8 characters"
                    className="input pr-16"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    disabled={submitting}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-xs font-semibold text-slate-500 hover:text-brand"
                  >
                    {showPassword ? "Hide" : "Show"}
                  </button>
                </div>
              </div>
              <button type="submit" disabled={submitting} className="btn-primary w-full">
                {submitting ? "Creating account..." : "Create Account"}
              </button>
            </form>

            <p className="mt-6 text-center text-xs text-slate-500">
              Already have an account?{" "}
              <Link to="/login" className="font-semibold text-brand hover:underline">
                Sign in
              </Link>
            </p>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
