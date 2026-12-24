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
        <div className="card w-full max-w-md p-8">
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
                className="input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={submitting}
              />
            </div>
            <div>
              <label htmlFor="user-login-password" className="label">Password</label>
              <input
                id="user-login-password"
                type="password"
                className="input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={submitting}
              />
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
      </main>
      <Footer />
    </div>
  );
}
