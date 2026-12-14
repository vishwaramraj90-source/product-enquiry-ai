import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage, formatPrice } from "../lib/api";
import Chatbot from "../components/Chatbot";
import CustomerNotificationBell, {
  CUSTOMER_TOKEN_EVENT,
  CUSTOMER_TOKEN_KEY,
} from "../components/CustomerNotificationBell";
import ProductImage from "../components/ProductImage";
import robot from "../assets/robot-assistant.jpeg";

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

export default function Home() {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [chatbotOpen, setChatbotOpen] = useState(false);

  const [detailProduct, setDetailProduct] = useState(null);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [fieldErrors, setFieldErrors] = useState({});

  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState(null);
  const [formError, setFormError] = useState("");

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const response = await api.get("/products");
      setProducts(response.data.products || []);
    } catch (error) {
      setLoadError(errorMessage(error, "Unable to load products."));
    } finally {
      setLoading(false);
    }
  }, []);

  // Load products
  useEffect(() => {
    loadProducts();
  }, [loadProducts]);

  // Close open modals on Escape
  useEffect(() => {
    if (!selectedProduct && !detailProduct) return;
    function onKeyDown(event) {
      if (event.key === "Escape") {
        if (selectedProduct) setSelectedProduct(null);
        else if (detailProduct) setDetailProduct(null);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [selectedProduct, detailProduct]);

  // Product categories
  const categories = useMemo(
    () => ["All", ...new Set(products.map((p) => p.category))],
    [products]
  );

  // Search and category filtering
  const filteredProducts = useMemo(() => {
    const q = search.trim().toLowerCase();
    return products.filter((product) => {
      const matchesSearch =
        !q ||
        product.name.toLowerCase().includes(q) ||
        product.description?.toLowerCase().includes(q) ||
        product.category?.toLowerCase().includes(q);

      const matchesCategory =
        category === "All" || product.category === category;

      return matchesSearch && matchesCategory;
    });
  }, [products, search, category]);

  function openDetails(product) {
    setDetailProduct(product);
  }

  // Open enquiry form
  function openEnquiry(product) {
    setDetailProduct(null);
    setSelectedProduct(product);
    setForm(EMPTY_FORM);
    setFieldErrors({});
    setSubmitResult(null);
    setFormError("");
  }

  function updateFormField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
    setFieldErrors((prev) => ({ ...prev, [field]: undefined }));
  }

  // Submit enquiry
  async function submitEnquiry(event) {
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
        product_id: selectedProduct.id,
      });

      const data = response.data || {};
      if (data.customer_token) {
        localStorage.setItem(CUSTOMER_TOKEN_KEY, data.customer_token);
        window.dispatchEvent(new Event(CUSTOMER_TOKEN_EVENT));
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
    <div className="min-h-screen bg-slate-50">
      {/* HEADER */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
          <Link
            to="/"
            className="text-xl font-extrabold tracking-tight text-navy sm:text-2xl"
          >
            Product<span className="text-brand">Enquiry</span> AI
          </Link>

          <nav className="hidden items-center gap-6 sm:flex">
            <a
              href="#products"
              className="text-sm font-medium text-slate-600 transition hover:text-brand"
            >
              Products
            </a>

            <a
              href="#about"
              className="text-sm font-medium text-slate-600 transition hover:text-brand"
            >
              About
            </a>

            <Link
              to="/admin/login"
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-sm font-semibold text-slate-700 transition hover:border-brand/40 hover:bg-slate-50 hover:text-brand"
            >
              Admin
            </Link>

            <CustomerNotificationBell />
          </nav>

          <div className="flex items-center gap-2 sm:hidden">
            <CustomerNotificationBell />
            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-expanded={mobileMenuOpen}
              aria-label="Toggle navigation menu"
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-semibold text-slate-700"
            >
              {mobileMenuOpen ? "Close" : "Menu"}
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <nav className="border-t border-slate-100 bg-white px-5 py-3 sm:hidden">
            <div className="flex flex-col gap-2">
              <a
                href="#products"
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-lg px-2 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Products
              </a>
              <a
                href="#about"
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-lg px-2 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                About
              </a>
              <Link
                to="/admin/login"
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-lg px-2 py-2 text-sm font-semibold text-brand hover:bg-violet-50"
              >
                Admin Login
              </Link>
            </div>
          </nav>
        )}
      </header>

      {/* HERO SECTION WITH AI ROBOT */}
      <section className="relative isolate overflow-hidden bg-gradient-to-br from-slate-950 via-[#17143d] to-[#31205e] px-5 py-14 text-white md:py-20">
        <div className="pointer-events-none absolute -left-24 top-10 h-72 w-72 rounded-full bg-violet-600/20 blur-3xl" />
        <div className="pointer-events-none absolute -right-20 bottom-0 h-80 w-80 rounded-full bg-blue-500/20 blur-3xl" />

        <div className="relative mx-auto grid max-w-7xl items-center gap-10 lg:grid-cols-2">
          {/* HERO TEXT */}
          <div className="text-center lg:text-left">
            <span className="inline-flex items-center gap-2 rounded-full border border-violet-300/30 bg-white/10 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-violet-200">
              <span className="h-2 w-2 rounded-full bg-green-400 shadow-[0_0_10px_#4ade80]" />
              AI-powered shopping assistant
            </span>

            <h1 className="mt-7 text-4xl font-extrabold leading-tight tracking-tight sm:text-5xl lg:text-6xl">
              Find the right product.
              <span className="mt-2 block bg-gradient-to-r from-violet-300 to-blue-300 bg-clip-text text-transparent">
                Ask us anything.
              </span>
            </h1>

            <p className="mx-auto mt-6 max-w-xl text-base leading-8 text-slate-300 lg:mx-0">
              Discover products, compare prices and get instant answers with
              our intelligent AI shopping assistant.
            </p>

            <div className="mt-8 flex flex-wrap justify-center gap-4 lg:justify-start">
              <a
                href="#products"
                className="rounded-xl bg-violet-600 px-7 py-3.5 text-sm font-bold text-white shadow-lg shadow-violet-900/30 transition hover:-translate-y-0.5 hover:bg-violet-700"
              >
                Explore Products →
              </a>

              <button
                type="button"
                onClick={() => setChatbotOpen(true)}
                className="rounded-xl border border-white/20 bg-white/10 px-7 py-3.5 text-sm font-bold text-white backdrop-blur transition hover:bg-white/20"
              >
                Chat with AI
              </button>
            </div>

            <div className="mt-9 flex flex-wrap justify-center gap-5 text-xs text-slate-300 lg:justify-start">
              <span>✦ Smart recommendations</span>
              <span>✦ Instant product answers</span>
              <span>✦ Easy enquiries</span>
            </div>
          </div>

          {/* ROBOT IMAGE */}
          <div className="relative mx-auto flex w-full max-w-lg items-center justify-center">
            <div className="absolute h-72 w-72 rounded-full bg-violet-500/20 blur-3xl md:h-96 md:w-96" />

            <div className="relative w-full animate-[float_5s_ease-in-out_infinite]">
              <img
                src={robot}
                alt="Product Enquiry AI robot assistant"
                className="relative z-10 mx-auto max-h-[430px] w-full object-contain drop-shadow-[0_15px_40px_rgba(139,92,246,0.35)]"
              />
            </div>

            <div className="absolute bottom-5 left-1/2 z-20 -translate-x-1/2 whitespace-nowrap rounded-full border border-white/15 bg-white/10 px-5 py-2.5 text-xs font-semibold text-white shadow-xl backdrop-blur-lg">
              ✨ Your Smart Shopping Assistant
            </div>
          </div>
        </div>

        {/* FLOAT ANIMATION */}
        <style>{`
          @keyframes float {
            0%, 100% {
              transform: translateY(0);
            }
            50% {
              transform: translateY(-12px);
            }
          }
        `}</style>
      </section>

      {/* PRODUCTS SECTION */}
      <main id="products" className="mx-auto max-w-7xl px-5 py-14">
        <div className="mb-8 flex flex-col justify-between gap-5 md:flex-row md:items-end">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wider text-brand">
              Our catalogue
            </p>

            <h2 className="mt-2 text-3xl font-bold text-slate-900">
              Explore Products
            </h2>

            <p className="mt-2 text-sm text-slate-500">
              Choose a product to view details or send your enquiry.
            </p>
          </div>

          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search products..."
            aria-label="Search products"
            className="input w-full md:max-w-xs"
          />
        </div>

        {/* CATEGORY FILTERS */}
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap gap-2">
            {categories.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setCategory(item)}
                className={`rounded-full px-5 py-2 text-sm font-semibold transition ${
                  category === item
                    ? "bg-brand text-white shadow-sm"
                    : "border border-slate-200 bg-white text-slate-600 hover:border-brand hover:text-brand"
                }`}
              >
                {item}
              </button>
            ))}
          </div>

          {!loading && !loadError && (
            <p className="text-xs font-medium text-slate-500">
              Showing {filteredProducts.length} of {products.length} products
            </p>
          )}
        </div>

        {/* LOADING */}
        {loading && (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" aria-label="Loading products">
            {[1, 2, 3, 4].map((item) => (
              <div
                key={item}
                className="overflow-hidden rounded-2xl border border-slate-200 bg-white p-5 shadow-sm animate-pulse"
              >
                <div className="h-44 rounded-xl bg-slate-200" />
                <div className="mt-4 h-3 w-20 rounded bg-slate-200" />
                <div className="mt-3 h-5 w-3/4 rounded bg-slate-200" />
                <div className="mt-2 h-4 w-full rounded bg-slate-100" />
                <div className="mt-5 h-9 w-full rounded-lg bg-slate-200" />
              </div>
            ))}
          </div>
        )}

        {/* ERROR */}
        {loadError && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-center text-sm text-red-700">
            <p>{loadError}</p>
            <button
              type="button"
              onClick={loadProducts}
              className="btn-secondary mt-3"
            >
              Retry
            </button>
          </div>
        )}

        {/* EMPTY RESULTS */}
        {!loading && !loadError && filteredProducts.length === 0 && (
          <div className="rounded-xl border border-slate-200 bg-white p-12 text-center">
            <h3 className="text-lg font-semibold text-slate-800">
              No products found
            </h3>

            <p className="mt-2 text-sm text-slate-500">
              Try another search or category.
            </p>

            {(search || category !== "All") && (
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setCategory("All");
                }}
                className="btn-secondary mt-4"
              >
                Reset filters
              </button>
            )}
          </div>
        )}

        {/* PRODUCT CARDS */}
        {!loading && !loadError && filteredProducts.length > 0 && (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {filteredProducts.map((product) => (
              <article
                key={product.id}
                className="group flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-lg"
              >
                <button
                  type="button"
                  onClick={() => openDetails(product)}
                  className="relative flex aspect-[4/3] w-full items-center justify-center overflow-hidden bg-slate-100 p-3 text-left focus:outline-none focus:ring-2 focus:ring-inset focus:ring-brand"
                  aria-label={`View details for ${product.name}`}
                >
                  <ProductImage
                    src={product.image_url}
                    alt={product.name}
                    className="h-full w-full object-contain transition duration-300 group-hover:scale-105"
                  />
                </button>

                <div className="flex flex-1 flex-col p-5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-brand">
                    {product.category}
                  </p>

                  <h3 className="mt-2 text-lg font-bold text-slate-900">
                    <button
                      type="button"
                      onClick={() => openDetails(product)}
                      className="text-left hover:text-brand"
                    >
                      {product.name}
                    </button>
                  </h3>

                  <p className="mt-2 line-clamp-2 min-h-10 text-sm leading-5 text-slate-500">
                    {product.description || "Contact us for product details."}
                  </p>

                  <p className="mt-4 text-xl font-extrabold text-slate-900">
                    {formatPrice(product.price)}
                  </p>

                  <div className="mt-auto flex gap-2 pt-5">
                    <button
                      type="button"
                      onClick={() => openDetails(product)}
                      className="btn-secondary px-3"
                    >
                      Details
                    </button>
                    <button
                      type="button"
                      onClick={() => openEnquiry(product)}
                      className="btn-primary flex-1"
                    >
                      Send Enquiry
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </main>

      {/* ABOUT SECTION */}
      <section
        id="about"
        className="border-t border-slate-200 bg-white px-5 py-14"
      >
        <div className="mx-auto max-w-5xl">
          <div className="text-center">
            <h2 className="text-2xl font-bold text-slate-900">
              How Product Enquiry Works
            </h2>
            <p className="mx-auto mt-3 max-w-2xl text-sm leading-6 text-slate-500">
              Browse our catalogue, select a product and send your details.
              Our team reviews every enquiry and follows up promptly.
            </p>
          </div>

          <div className="mt-10 grid gap-6 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-5">
              <p className="text-xs font-bold uppercase tracking-wider text-brand">
                Step 1
              </p>
              <h3 className="mt-2 font-semibold text-slate-900">
                Explore & Compare
              </h3>
              <p className="mt-1 text-sm text-slate-600">
                Filter products by category, inspect full details, or ask our AI assistant for tailored recommendations.
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-5">
              <p className="text-xs font-bold uppercase tracking-wider text-brand">
                Step 2
              </p>
              <h3 className="mt-2 font-semibold text-slate-900">
                Submit an Enquiry
              </h3>
              <p className="mt-1 text-sm text-slate-600">
                Send your contact details and questions directly from any product card or AI recommendation.
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-5">
              <p className="text-xs font-bold uppercase tracking-wider text-brand">
                Step 3
              </p>
              <h3 className="mt-2 font-semibold text-slate-900">
                Instant Notification
              </h3>
              <p className="mt-1 text-sm text-slate-600">
                Your enquiry is saved securely and our team is notified immediately so we can respond fast.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* FOOTER */}
      <footer className="bg-navy px-5 py-6 text-center text-sm text-slate-300">
        © {new Date().getFullYear()} Product Enquiry AI. All rights reserved.
      </footer>

      {/* PRODUCT DETAILS MODAL */}
      {detailProduct && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/60 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="detail-product-title"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) {
              setDetailProduct(null);
            }
          }}
        >
          <div className="my-auto w-full max-w-2xl overflow-hidden rounded-2xl bg-white shadow-2xl">
            <div className="grid sm:grid-cols-2">
              <div className="flex aspect-square items-center justify-center bg-slate-100 p-6">
                <ProductImage
                  src={detailProduct.image_url}
                  alt={detailProduct.name}
                  className="h-full w-full object-contain"
                />
              </div>

              <div className="flex flex-col p-6">
                <div className="flex items-start justify-between gap-3">
                  <span className="rounded-full bg-violet-50 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-brand">
                    {detailProduct.category}
                  </span>
                  <button
                    type="button"
                    onClick={() => setDetailProduct(null)}
                    className="rounded-lg px-2.5 py-0.5 text-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    aria-label="Close product details"
                  >
                    ×
                  </button>
                </div>

                <h2
                  id="detail-product-title"
                  className="mt-3 text-2xl font-bold text-slate-900"
                >
                  {detailProduct.name}
                </h2>

                <p className="mt-2 text-2xl font-extrabold text-brand">
                  {formatPrice(detailProduct.price)}
                </p>

                <p className="mt-4 flex-1 whitespace-pre-line text-sm leading-6 text-slate-600">
                  {detailProduct.description ||
                    "Contact us to learn more about specifications, bulk pricing and availability."}
                </p>

                <div className="mt-6 flex gap-3">
                  <button
                    type="button"
                    onClick={() => setDetailProduct(null)}
                    className="btn-secondary"
                  >
                    Close
                  </button>
                  <button
                    type="button"
                    onClick={() => openEnquiry(detailProduct)}
                    className="btn-primary flex-1"
                  >
                    Send Enquiry
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ENQUIRY MODAL */}
      {selectedProduct && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/60 p-4"
          role="dialog"
          aria-modal="true"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) {
              setSelectedProduct(null);
            }
          }}
        >
          <div className="my-auto w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="h-14 w-14 shrink-0 overflow-hidden rounded-xl border border-slate-200 bg-slate-100 p-1">
                  <ProductImage
                    src={selectedProduct.image_url}
                    alt={selectedProduct.name}
                    className="h-full w-full object-contain"
                    fallbackText=""
                  />
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-brand">
                    Product enquiry
                  </p>
                  <h2 className="mt-0.5 text-xl font-bold text-slate-900">
                    {selectedProduct.name}
                  </h2>
                  <p className="mt-0.5 text-sm font-medium text-slate-500">
                    {formatPrice(selectedProduct.price)}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setSelectedProduct(null)}
                className="rounded-lg px-3 py-1 text-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                aria-label="Close enquiry form"
              >
                ×
              </button>
            </div>

            {/* SUBMISSION RESULT */}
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
                  <p className="mt-2 text-sm text-amber-800">
                    {submitResult.warning}
                  </p>
                )}

                <button
                  type="button"
                  onClick={() => setSelectedProduct(null)}
                  className="btn-primary mt-4"
                >
                  Close
                </button>
              </div>
            ) : (
              /* ENQUIRY FORM */
              <form onSubmit={submitEnquiry} noValidate className="mt-6 space-y-4">
                <div>
                  <label htmlFor="enquiry-name" className="label">
                    Your name
                  </label>
                  <input
                    id="enquiry-name"
                    className="input"
                    required
                    maxLength={100}
                    value={form.customer_name}
                    onChange={(e) =>
                      updateFormField("customer_name", e.target.value)
                    }
                    placeholder="Enter your name"
                  />
                  {fieldErrors.customer_name && (
                    <p className="mt-1 text-xs text-red-600">
                      {fieldErrors.customer_name}
                    </p>
                  )}
                </div>

                <div>
                  <label htmlFor="enquiry-email" className="label">
                    Email address
                  </label>
                  <input
                    id="enquiry-email"
                    type="email"
                    className="input"
                    required
                    value={form.email}
                    onChange={(e) => updateFormField("email", e.target.value)}
                    placeholder="you@example.com"
                  />
                  {fieldErrors.email && (
                    <p className="mt-1 text-xs text-red-600">
                      {fieldErrors.email}
                    </p>
                  )}
                </div>

                <div>
                  <label htmlFor="enquiry-phone" className="label">
                    Phone number
                  </label>
                  <input
                    id="enquiry-phone"
                    type="tel"
                    className="input"
                    required
                    maxLength={20}
                    value={form.phone}
                    onChange={(e) => updateFormField("phone", e.target.value)}
                    placeholder="Enter your phone number"
                  />
                  {fieldErrors.phone && (
                    <p className="mt-1 text-xs text-red-600">
                      {fieldErrors.phone}
                    </p>
                  )}
                </div>

                <div>
                  <label htmlFor="enquiry-message" className="label">
                    Your message
                  </label>
                  <textarea
                    id="enquiry-message"
                    className="input min-h-24"
                    required
                    maxLength={2000}
                    value={form.message}
                    onChange={(e) => updateFormField("message", e.target.value)}
                    placeholder="What would you like to know about this product?"
                  />
                  {fieldErrors.message && (
                    <p className="mt-1 text-xs text-red-600">
                      {fieldErrors.message}
                    </p>
                  )}
                </div>

                {formError && (
                  <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                    {formError}
                  </p>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="btn-primary w-full"
                >
                  {submitting ? "Submitting..." : "Submit Enquiry"}
                </button>

                <p className="text-center text-xs text-slate-400">
                  Your details will be used to respond to this enquiry.
                </p>
              </form>
            )}
          </div>
        </div>
      )}

      {/* AI CHATBOT */}
      <Chatbot
        open={chatbotOpen}
        onOpenChange={setChatbotOpen}
        onSelectProduct={openEnquiry}
      />
    </div>
  );
}
