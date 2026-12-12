
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage, formatPrice, getImageUrl } from "../lib/api";
import Chatbot from "../components/Chatbot";
import robot from "../assets/robot-assistant.jpeg";

export default function Home() {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All");

  const [selectedProduct, setSelectedProduct] = useState(null);
  const [form, setForm] = useState({
    customer_name: "",
    email: "",
    phone: "",
    message: "",
  });

  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState("");
  const [formError, setFormError] = useState("");

  // Load products
  useEffect(() => {
    async function loadProducts() {
      try {
        const response = await api.get("/products");
        setProducts(response.data.products || []);
      } catch (error) {
        setLoadError(errorMessage(error, "Unable to load products."));
      } finally {
        setLoading(false);
      }
    }

    loadProducts();
  }, []);

  // Product categories
  const categories = useMemo(
    () => ["All", ...new Set(products.map((p) => p.category))],
    [products]
  );

  // Search and category filtering
  const filteredProducts = products.filter((product) => {
    const matchesSearch =
      product.name.toLowerCase().includes(search.toLowerCase()) ||
      product.description?.toLowerCase().includes(search.toLowerCase());

    const matchesCategory =
      category === "All" || product.category === category;

    return matchesSearch && matchesCategory;
  });

  // Open enquiry form
  function openEnquiry(product) {
    setSelectedProduct(product);
    setForm({
      customer_name: "",
      email: "",
      phone: "",
      message: "",
    });
    setSuccess("");
    setFormError("");
  }

  // Submit enquiry
  async function submitEnquiry(event) {
    event.preventDefault();
    setSubmitting(true);
    setFormError("");
    setSuccess("");

    try {
      const response = await api.post("/enquiries", {
        ...form,
        product_id: selectedProduct.id,
      });

      setSuccess(response.data.message);
      setForm({
        customer_name: "",
        email: "",
        phone: "",
        message: "",
      });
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
            className="text-2xl font-extrabold tracking-tight text-navy"
          >
            Product<span className="text-brand">Enquiry</span> AI
          </Link>

          <nav className="flex items-center gap-5">
            <a
              href="#products"
              className="text-sm font-medium text-slate-600 hover:text-brand"
            >
              Products
            </a>

            <a
              href="#about"
              className="text-sm font-medium text-slate-600 hover:text-brand"
            >
              About
            </a>

            <Link
              to="/admin/login"
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Admin
            </Link>
          </nav>
        </div>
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
                className="rounded-xl bg-violet-600 px-7 py-3.5 text-sm font-bold text-white shadow-lg shadow-violet-900/30 transition hover:-translate-y-1 hover:bg-violet-700"
              >
                Explore Products →
              </a>

              <button
                type="button"
                onClick={() =>
                  document.querySelector('[aria-label="Open chatbot"]')?.click()
                }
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
              Choose a product and send your enquiry.
            </p>
          </div>

          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search products..."
            className="input w-full md:max-w-xs"
          />

        </div>

        {/* CATEGORY FILTERS */}
        <div className="mb-8 flex flex-wrap gap-2">
          {categories.map((item) => (
            <button
              key={item}
              onClick={() => setCategory(item)}
              className={`rounded-full px-5 py-2 text-sm font-semibold transition ${
                category === item
                  ? "bg-brand text-white"
                  : "border border-slate-200 bg-white text-slate-600 hover:border-brand hover:text-brand"
              }`}
            >
              {item}
            </button>
          ))}
        </div>

        {/* LOADING */}
        {loading && (
          <p className="py-16 text-center text-slate-500">
            Loading products...
          </p>
        )}

        {/* ERROR */}
        {loadError && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-center text-sm text-red-700">
            {loadError}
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
          </div>
        )}

        {/* PRODUCT CARDS */}
        {!loading && !loadError && filteredProducts.length > 0 && (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">

            {filteredProducts.map((product) => (
              <article
                key={product.id}
                className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-lg"
              >

                <div className="flex h-56 items-center justify-center overflow-hidden bg-slate-100">

                  {product.image_url ? (
                    <img
                      src={getImageUrl(product.image_url)}
                      alt={product.name}
                      className="h-full w-full object-contain"
                    />
                  ) : (
                    <span className="text-sm text-slate-400">
                      No image available
                    </span>
                  )}

                </div>

                <div className="p-5">

                  <p className="text-xs font-semibold uppercase tracking-wider text-brand">
                    {product.category}
                  </p>

                  <h3 className="mt-2 text-lg font-bold text-slate-900">
                    {product.name}
                  </h3>

                  <p className="mt-2 line-clamp-2 min-h-10 text-sm leading-5 text-slate-500">
                    {product.description || "Contact us for product details."}
                  </p>

                  <p className="mt-4 text-xl font-extrabold text-slate-900">
                    {formatPrice(product.price)}
                  </p>

                  <button
                    onClick={() => openEnquiry(product)}
                    className="btn-primary mt-5 w-full"
                  >
                    Send Enquiry
                  </button>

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
        <div className="mx-auto max-w-4xl text-center">

          <h2 className="text-2xl font-bold text-slate-900">
            How Product Enquiry Works
          </h2>

          <p className="mx-auto mt-3 max-w-2xl text-sm leading-6 text-slate-500">
            Browse our catalogue, select a product and send your details.
            Our team can review your enquiry and follow up with you.
          </p>

        </div>
      </section>

      {/* FOOTER */}
      <footer className="bg-navy px-5 py-6 text-center text-sm text-slate-300">
        © {new Date().getFullYear()} Product Enquiry AI. All rights reserved.
      </footer>

      {/* ENQUIRY MODAL */}
      {selectedProduct && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/60 p-4"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) {
              setSelectedProduct(null);
            }
          }}
        >

          <div className="my-auto w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl">

            <div className="flex items-start justify-between gap-4">

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-brand">
                  Product enquiry
                </p>

                <h2 className="mt-1 text-xl font-bold text-slate-900">
                  {selectedProduct.name}
                </h2>

                <p className="mt-1 text-sm text-slate-500">
                  {formatPrice(selectedProduct.price)}
                </p>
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

            {/* SUCCESS MESSAGE */}
            {success ? (
              <div className="mt-6 rounded-xl border border-green-200 bg-green-50 p-5">

                <p className="font-semibold text-green-800">
                  {success}
                </p>

                <button
                  onClick={() => setSelectedProduct(null)}
                  className="btn-primary mt-4"
                >
                  Close
                </button>

              </div>
            ) : (

              /* ENQUIRY FORM */
              <form onSubmit={submitEnquiry} className="mt-6 space-y-4">

                <div>
                  <label className="label">Your name</label>

                  <input
                    className="input"
                    required
                    maxLength={100}
                    value={form.customer_name}
                    onChange={(e) =>
                      setForm({ ...form, customer_name: e.target.value })
                    }
                    placeholder="Enter your name"
                  />
                </div>

                <div>
                  <label className="label">Email address</label>

                  <input
                    type="email"
                    className="input"
                    required
                    value={form.email}
                    onChange={(e) =>
                      setForm({ ...form, email: e.target.value })
                    }
                    placeholder="you@example.com"
                  />
                </div>

                <div>
                  <label className="label">Phone number</label>

                  <input
                    type="tel"
                    className="input"
                    required
                    maxLength={20}
                    value={form.phone}
                    onChange={(e) =>
                      setForm({ ...form, phone: e.target.value })
                    }
                    placeholder="Enter your phone number"
                  />
                </div>

                <div>
                  <label className="label">Your message</label>

                  <textarea
                    className="input min-h-24"
                    required
                    maxLength={2000}
                    value={form.message}
                    onChange={(e) =>
                      setForm({ ...form, message: e.target.value })
                    }
                    placeholder="What would you like to know about this product?"
                  />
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
      <Chatbot onSelectProduct={openEnquiry} />

    </div>
  );
}
