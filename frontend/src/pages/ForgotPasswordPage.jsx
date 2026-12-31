import { useState } from "react";
import { Link } from "react-router-dom";
import Alert from "../components/Alert";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import { api, errorMessage } from "../lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSuccess("");
    const trimmed = email.trim();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(trimmed)) {
      setError("Enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      const { data } = await api.post("/auth/forgot-password", { email: trimmed });
      setSuccess(
        data?.message ||
          "If an account with that email exists, a password reset link has been sent."
      );
    } catch (err) {
      setError(errorMessage(err, "Unable to process password reset request."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <Navbar showSearch={false} />
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="card w-full max-w-md p-8 shadow-soft">
          <span className="badge-brand">Account Recovery</span>
          <h1 className="mt-3 text-2xl font-bold text-slate-900">Forgot your password?</h1>
          <p className="mt-1.5 text-sm text-slate-500">
            Enter your registered email address and we&apos;ll send you a secure, single-use reset link.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
            <Alert type="error" message={error} onClose={() => setError("")} />
            <Alert type="success" message={success} onClose={() => setSuccess("")} />

            <div>
              <label htmlFor="forgot-email" className="label">Email address</label>
              <input
                id="forgot-email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                className="input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={submitting}
              />
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full">
              {submitting ? "Sending reset link..." : "Send Reset Link"}
            </button>
          </form>

          <div className="mt-6 flex items-center justify-between text-xs text-slate-500">
            <Link to="/login" className="font-semibold text-brand hover:underline">
              ← Back to Login
            </Link>
            <Link to="/register" className="font-semibold text-slate-600 hover:text-brand">
              Create account
            </Link>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
