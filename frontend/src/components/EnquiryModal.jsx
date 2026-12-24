import { useEffect, useState } from "react";
import { api, errorMessage, formatPrice } from "../lib/api";
import { CUSTOMER_TOKEN_EVENT, CUSTOMER_TOKEN_KEY } from "./CustomerNotificationBell";
import ProductImage from "./ProductImage";

const EMPTY_FORM = {
  customer_name: "",
  email: "",
  phone: "",
  message: "",
};

function validateEnquiryForm(form) {
  const errors = {};
  const name = form.customer_name.trim();
  const email = form.email.trim();
  const phone = form.phone.trim();
  const message = form.message.trim();

  if (!name || name.length > 100) {
    errors.customer_name = "Enter your name (1–100 characters).";
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) || email.length > 254) {
    errors.email = "Enter a valid email address.";
  }
  const phoneDigits = phone.replace(/\D/g, "");
  if (!/^[0-9+\-\s()]{7,20}$/.test(phone) || phoneDigits.length < 7) {
    errors.phone = "Enter a valid phone number (at least 7 digits).";
  }
  if (!message || message.length > 2000) {
    errors.message = "Please enter your enquiry message (max 2000 characters).";
  }
  return errors;
}

export default function EnquiryModal({ product, onClose }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState(null);
  const [formError, setFormError] = useState("");

  useEffect(() => {
    setForm(EMPTY_FORM);
    setFieldErrors({});
    setSubmitResult(null);
    setFormError("");
  }, [product?.id]);

  if (!product) return null;

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
    setFieldErrors((prev) => ({ ...prev, [field]: undefined }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setFormError("");
    setSubmitResult(null);

    const errors = validateEnquiryForm(form);
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    try {
      const response = await api.post("/enquiries", {
        customer_name: form.customer_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        message: form.message.trim(),
        product_id: product.id,
      });

      const data = response.data || {};
      if (data.customer_token) {
        try {
          localStorage.setItem(CUSTOMER_TOKEN_KEY, data.customer_token);
          window.dispatchEvent(new Event(CUSTOMER_TOKEN_EVENT));
        } catch {
          // Ignore storage issues.
        }
      }
      setSubmitResult({
        message: data.message || "Your enquiry has been submitted successfully.",
        warning: data.warning || "",
        emailFailed: data.email_sent === false,
      });
      setForm(EMPTY_FORM);
    } catch (error) {
      setFormError(
        errorMessage(error, "Unable to submit your enquiry. Please try again.")
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/60 p-4"
      role="dialog"
      aria-modal="true"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="my-auto w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-14 w-14 shrink-0 overflow-hidden rounded-xl border border-slate-200 bg-slate-100 p-1">
              <ProductImage
                src={product.image_url}
                alt={product.name}
                className="h-full w-full object-contain"
                fallbackText=""
              />
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-brand">
                Product enquiry
              </p>
              <h2 className="mt-0.5 text-xl font-bold text-slate-900">
                {product.name}
              </h2>
              <p className="mt-0.5 text-sm font-medium text-slate-500">
                {formatPrice(product.price)}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg px-3 py-1 text-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close enquiry form"
          >
            ×
          </button>
        </div>

        {submitResult ? (
          <div
            className={`mt-6 rounded-xl border p-5 ${
              submitResult.emailFailed
                ? "border-amber-200 bg-amber-50"
                : "border-green-200 bg-green-50"
            }`}
          >
            <p
              className={`font-semibold ${
                submitResult.emailFailed ? "text-amber-900" : "text-green-800"
              }`}
            >
              {submitResult.message}
            </p>
            {submitResult.warning && !submitResult.emailFailed && (
              <p className="mt-2 text-sm text-amber-800">{submitResult.warning}</p>
            )}
            <button type="button" onClick={onClose} className="btn-primary mt-4">
              Close
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
            <div>
              <label htmlFor="enquiry-name" className="label">Your name</label>
              <input
                id="enquiry-name"
                className="input"
                required
                maxLength={100}
                value={form.customer_name}
                onChange={(e) => updateField("customer_name", e.target.value)}
                placeholder="Enter your name"
              />
              {fieldErrors.customer_name && (
                <p className="mt-1 text-xs text-red-600">{fieldErrors.customer_name}</p>
              )}
            </div>

            <div>
              <label htmlFor="enquiry-email" className="label">Email address</label>
              <input
                id="enquiry-email"
                type="email"
                className="input"
                required
                value={form.email}
                onChange={(e) => updateField("email", e.target.value)}
                placeholder="you@example.com"
              />
              {fieldErrors.email && (
                <p className="mt-1 text-xs text-red-600">{fieldErrors.email}</p>
              )}
            </div>

            <div>
              <label htmlFor="enquiry-phone" className="label">Phone number</label>
              <input
                id="enquiry-phone"
                type="tel"
                className="input"
                required
                maxLength={20}
                value={form.phone}
                onChange={(e) => updateField("phone", e.target.value)}
                placeholder="Enter your phone number"
              />
              {fieldErrors.phone && (
                <p className="mt-1 text-xs text-red-600">{fieldErrors.phone}</p>
              )}
            </div>

            <div>
              <label htmlFor="enquiry-message" className="label">Your message</label>
              <textarea
                id="enquiry-message"
                className="input min-h-24"
                required
                maxLength={2000}
                value={form.message}
                onChange={(e) => updateField("message", e.target.value)}
                placeholder="What would you like to know about this product?"
              />
              {fieldErrors.message && (
                <p className="mt-1 text-xs text-red-600">{fieldErrors.message}</p>
              )}
            </div>

            {formError && (
              <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{formError}</p>
            )}

            <button type="submit" disabled={submitting} className="btn-primary w-full">
              {submitting ? "Submitting..." : "Submit Enquiry"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
