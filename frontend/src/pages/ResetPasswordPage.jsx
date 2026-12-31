import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Alert from "../components/Alert";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import { api, errorMessage } from "../lib/api";

export default function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = (searchParams.get("token") || "").trim();

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (!token) {
      setError("Reset token is missing. Please request a new password reset link.");
      return;
    }
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const { data } = await api.post("/auth/reset-password", {
        token,
        new_password: newPassword,
      });
      setSuccess(
        data?.message || "Password has been reset successfully. You can now log in."
      );
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(errorMessage(err, "Invalid or expired password reset link."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <Navbar showSearch={false} />
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="card w-full max-w-md p-8 shadow-soft">
          <span className="badge-brand">Security Update</span>
          <h1 className="mt-3 text-2xl font-bold text-slate-900">Set a new password</h1>
          <p className="mt-1.5 text-sm text-slate-500">
            Choose a strong password of at least 8 characters. Existing sessions will be signed out automatically.
          </p>

          {!token ? (
            <div className="mt-6 space-y-4">
              <Alert
                type="error"
                message="Invalid or missing password reset token. Please request a fresh link."
              />
              <Link to="/forgot-password" className="btn-primary w-full">
                Request New Reset Link
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
              <Alert type="error" message={error} onClose={() => setError("")} />
              <Alert type="success" message={success} onClose={() => setSuccess("")} />

              {!success ? (
                <>
                  <div>
                    <label htmlFor="reset-new-password" className="label">New password</label>
                    <div className="relative">
                      <input
                        id="reset-new-password"
                        type={showPassword ? "text" : "password"}
                        autoComplete="new-password"
                        placeholder="At least 8 characters"
                        className="input pr-16"
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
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

                  <div>
                    <label htmlFor="reset-confirm-password" className="label">Confirm new password</label>
                    <input
                      id="reset-confirm-password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="new-password"
                      placeholder="Re-enter your new password"
                      className="input"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      disabled={submitting}
                    />
                  </div>

                  <button type="submit" disabled={submitting} className="btn-primary w-full">
                    {submitting ? "Updating password..." : "Reset Password"}
                  </button>
                </>
              ) : (
                <Link to="/login" className="btn-primary w-full">
                  Go to Sign In
                </Link>
              )}
            </form>
          )}

          <p className="mt-6 text-center text-xs text-slate-500">
            <Link to="/login" className="font-semibold text-brand hover:underline">
              ← Back to Login
            </Link>
          </p>
        </div>
      </main>
      <Footer />
    </div>
  );
}
