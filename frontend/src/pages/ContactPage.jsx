import { useEffect, useState } from "react";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import { CUSTOMER_TOKEN_EVENT, CUSTOMER_TOKEN_KEY } from "../components/CustomerNotificationBell";
import { api, errorMessage } from "../lib/api";

export default function ContactPage() {
  const [products, setProducts] = useState([]);
  const [form, setForm] = useState({
    product_id: "",
    customer_name: "",
    email: "",
    phone: "",
    message: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/products")
      .then((res) => {
        const list = res.data.products || [];
        setProducts(list);
        if (list.length > 0) {
          setForm((prev) => ({ ...prev, product_id: list[0].id }));
        }
      })
      .catch(() => {});
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    setResult(null);

    try {
      const { data } = await api.post("/enquiries", form);
      if (data.customer_token) {
        try {
          localStorage.setItem(CUSTOMER_TOKEN_KEY, data.customer_token);
          window.dispatchEvent(new Event(CUSTOMER_TOKEN_EVENT));
        } catch {
          // Ignore storage errors.
        }
      }
      setResult({
        message: data.message,
        warning: data.warning || "",
        emailFailed: data.email_sent === false,
      });
      setForm((prev) => ({ ...prev, customer_name: "", email: "", phone: "", message: "" }));
    } catch (err) {
      setError(errorMessage(err, "Unable to send your enquiry."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-3xl px-5 py-12">
        <div className="mb-8">
          <span className="badge-brand">Support &amp; Product Enquiries</span>
          <h1 className="mt-2 text-3xl font-bold text-slate-900">Contact PricePilot AI</h1>
          <p className="mt-1 text-sm text-slate-500">
            Have a question about bulk pricing, product variants, or merchant offers? Send us an enquiry.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="card space-y-4">
          {result && (
            <div
              className={`rounded-xl border p-4 text-sm ${
                result.emailFailed
                  ? "border-amber-200 bg-amber-50 text-amber-900"
                  : "border-emerald-200 bg-emerald-50 text-emerald-800"
              }`}
            >
              <p className="font-semibold">{result.message}</p>
              {result.warning && !result.emailFailed && (
                <p className="mt-1 text-xs">{result.warning}</p>
              )}
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <div>
            <label htmlFor="contact-product" className="label">Product</label>
            <select
              id="contact-product"
              required
              value={form.product_id}
              onChange={(e) => setForm({ ...form, product_id: e.target.value })}
              className="input"
            >
              {products.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="contact-name" className="label">Your name</label>
              <input
                id="contact-name"
                required
                className="input"
                value={form.customer_name}
                onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="contact-phone" className="label">Phone number</label>
              <input
                id="contact-phone"
                required
                className="input"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label htmlFor="contact-email" className="label">Email address</label>
            <input
              id="contact-email"
              type="email"
              required
              className="input"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
          </div>

          <div>
            <label htmlFor="contact-message" className="label">Message</label>
            <textarea
              id="contact-message"
              required
              rows={4}
              className="input"
              value={form.message}
              onChange={(e) => setForm({ ...form, message: e.target.value })}
              placeholder="Tell us what you need..."
            />
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? "Sending..." : "Submit Enquiry"}
          </button>
        </form>
      </main>

      <Footer />
    </div>
  );
}
