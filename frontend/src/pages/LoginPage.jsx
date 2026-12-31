import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import Alert from "../components/Alert";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import { errorMessage } from "../lib/api";

export default function UserLoginPage() {
  const { isUserAuthenticated, userLogin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (isUserAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setSubmitting(true);
    try {
      await userLogin(email.trim(), password);
      navigate(location.state?.from || "/dashboard", { replace: true });
    } catch (err) {
      setError(errorMessage(err, "Login failed. Check your credentials."));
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
                PricePilot AI
              </span>
              <h2 className="mt-5 text-3xl font-extrabold leading-tight">
                Never miss a price drop again.
              </h2>
              <p className="mt-3 text-sm leading-6 text-violet-100/90">
                Sign in to manage your saved wishlists, target price alerts across variants, and personalized deal notifications.
              </p>
            </div>
            <ul className="space-y-2.5 text-xs text-violet-100">
              <li className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                Instant email &amp; in-app drop alerts
              </li>
              <li className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                Variant-accurate cross-store tracking
              </li>
              <li className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                Powered by grounded Gemini AI summaries
              </li>
            </ul>
          </div>

          <div className="p-8 sm:p-10">
            <span className="badge-brand">Shopper Account</span>
            <h1 className="mt-3 text-2xl font-bold text-slate-900">Sign in to PricePilot AI</h1>
            <p className="mt-1 text-sm text-slate-500">
              Access your wishlist, price alerts, and notifications.
            </p>

            <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
              <Alert type="error" message={error} onClose={() => setError("")} />
              <div>
                <label htmlFor="user-login-email" className="label">Email</label>
                <input
                  id="user-login-email"
                  type="email"
                  autoComplete="email"
                  className="input"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={submitting}
                />
              </div>
              <div>
                <div className="flex items-center justify-between">
                  <label htmlFor="user-login-password" className="label">Password</label>
                  <Link
                    to="/forgot-password"
                    className="mb-1.5 text-xs font-semibold text-brand hover:underline"
                  >
                    Forgot password?
                  </Link>
                </div>
                <div className="relative">
                  <input
                    id="user-login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    className="input pr-16"
                    placeholder="Enter your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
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
                {submitting ? "Signing in..." : "Sign in"}
              </button>
            </form>

            <p className="mt-6 text-center text-xs text-slate-500">
              New to PricePilot AI?{" "}
              <Link to="/register" className="font-semibold text-brand hover:underline">
                Create a free account
              </Link>
            </p>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
