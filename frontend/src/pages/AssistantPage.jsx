import { useState } from "react";
import { Link } from "react-router-dom";
import EnquiryModal from "../components/EnquiryModal";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PlatformLogo from "../components/PlatformLogo";
import ProductImage from "../components/ProductImage";
import { api, errorMessage, formatPrice } from "../lib/api";
import { formatUpdatedAt } from "../lib/offerMeta";

const SAMPLE_PROMPTS = [
  "Best headphones under ₹2000",
  "Suggest a good wireless mouse for office work",
  "Which products have the lowest price today?",
  "Compare audio products in our catalog",
];

function inferSlug(name) {
  const clean = String(name || "").trim().toLowerCase();
  if (clean.includes("amazon")) return "amazon";
  if (clean.includes("flipkart")) return "flipkart";
  if (clean.includes("meesho")) return "meesho";
  if (clean.includes("myntra")) return "myntra";
  return "";
}

export default function AssistantPage() {
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId] = useState(() => `pp-${Date.now()}`);
  const [enquiryProduct, setEnquiryProduct] = useState(null);
  const [lastMode, setLastMode] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! I'm PricePilot AI, your intelligent shopping assistant. Ask me to compare products, find deals under a budget, or check availability!",
      products: [],
      mode: "",
    },
  ]);

  async function askAssistant(promptText) {
    const q = (promptText ?? message).trim();
    if (!q || loading) return;

    setMessages((prev) => [...prev, { role: "user", text: q }]);
    if (promptText === undefined) setMessage("");
    setLoading(true);

    try {
      const { data } = await api.post("/assistant/chat", {
        message: q,
        session_id: sessionId,
      });
      if (data.mode) setLastMode(data.mode);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: data.reply || "I couldn't generate a response.",
          products: data.products || [],
          mode: data.mode || "",
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: errorMessage(err, "AI assistant is temporarily unavailable."),
          products: [],
          mode: "error",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-5xl px-5 py-10 space-y-6">
        <div className="rounded-3xl bg-gradient-to-r from-[#1b1040] via-[#3b1d84] to-[#6d28d9] p-6 text-white shadow-soft sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-semibold">
                <span className="h-2 w-2 rounded-full bg-emerald-400" />
                {lastMode === "fallback" ? "Offline Catalog Summary Active" : "Powered by Gemini AI"}
              </span>
              <h1 className="mt-3 text-3xl font-extrabold">PricePilot AI Shopping Assistant</h1>
              <p className="mt-1 text-sm text-violet-100/90">
                Grounded strictly in catalog records — clearly flags Demo Estimate vs Official API prices.
              </p>
            </div>
            <Link
              to="/compare"
              className="rounded-xl bg-white px-4 py-2 text-xs font-bold text-brand shadow-sm transition hover:bg-violet-50"
            >
              Compare Prices
            </Link>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => askAssistant(p)}
              disabled={loading}
              className="rounded-full border border-violet-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-brand shadow-sm transition hover:border-brand hover:bg-violet-50 disabled:opacity-50"
            >
              {p}
            </button>
          ))}
        </div>

        <div className="card flex h-[560px] flex-col overflow-hidden p-0 shadow-soft">
          <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50/80 p-5">
            {messages.map((item, idx) => (
              <div key={idx} className="space-y-3">
                <div className={`flex ${item.role === "user" ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6 ${
                      item.role === "user"
                        ? "rounded-br-sm bg-gradient-to-r from-brand to-indigo-600 text-white shadow-sm"
                        : "rounded-bl-sm border border-slate-200 bg-white text-slate-800 shadow-sm"
                    }`}
                  >
                    {item.role === "assistant" && item.mode && item.mode !== "error" && (
                      <div className="mb-1.5">
                        <span className={item.mode === "gemini" ? "badge-live" : "badge-demo"}>
                          {item.mode === "gemini" ? "Gemini AI" : "Offline AI Fallback"}
                        </span>
                      </div>
                    )}
                    {item.text}
                  </div>
                </div>

                {item.role === "assistant" && item.products?.length > 0 && (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {item.products.map((prod) => {
                      const slug = prod.best_merchant_slug || inferSlug(prod.best_merchant);
                      const isDemo = Boolean(prod.best_deal_is_demo);
                      const isUnavailable = Boolean(prod.price_unavailable);
                      const priceLabel = isUnavailable
                        ? "Price unavailable"
                        : prod.best_deal_label || (isDemo ? "Demo Estimate" : "Catalog Price");
                      const updatedAt = formatUpdatedAt(prod.best_deal_last_updated);
                      return (
                        <div
                          key={prod.id}
                          className="flex gap-3 rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm transition hover:border-brand/40"
                        >
                          <div className="h-20 w-20 shrink-0 overflow-hidden rounded-xl bg-slate-50 p-1.5 ring-1 ring-slate-100">
                            <ProductImage src={prod.image_url} alt={prod.name} />
                          </div>
                          <div className="min-w-0 flex-1 space-y-1">
                            <p className="truncate font-bold text-slate-900">{prod.name}</p>
                            <div className="flex flex-wrap items-center gap-2">
                              <span className={`text-sm font-extrabold ${isUnavailable ? "text-slate-500" : "text-brand"}`}>
                                {isUnavailable ? "Price unavailable" : formatPrice(prod.lowest_total_price || prod.price)}
                              </span>
                              <span className={isDemo || isUnavailable ? "badge-demo" : "badge-live"}>
                                {isDemo ? "Demo Estimate" : priceLabel}
                              </span>
                            </div>
                            {updatedAt && (
                              <p className="text-[10px] text-slate-400">Updated {updatedAt}</p>
                            )}
                            {prod.best_merchant && (
                              <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
                                {slug && <PlatformLogo slug={slug} name={prod.best_merchant} size="xs" showName={false} />}
                                <span>Best on {prod.best_merchant}</span>
                              </div>
                            )}
                            <div className="flex flex-wrap gap-2 pt-1.5">
                              <Link to={`/compare?ids=${prod.id}`} className="btn-secondary px-2.5 py-1 text-xs">
                                Compare Prices
                              </Link>
                              <button
                                type="button"
                                onClick={() => setEnquiryProduct(prod)}
                                className="btn-primary px-2.5 py-1 text-xs"
                              >
                                Enquire
                              </button>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-500 shadow-sm">
                <span className="h-2 w-2 animate-pulse rounded-full bg-brand" />
                Thinking...
              </div>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              askAssistant();
            }}
            className="flex gap-2 border-t border-slate-200 bg-white p-4"
          >
            <input
              type="text"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Ask about budgets, comparisons, or specs..."
              maxLength={1000}
              disabled={loading}
              className="input flex-1"
            />
            <button type="submit" disabled={loading || !message.trim()} className="btn-primary px-6">
              Send
            </button>
          </form>
        </div>
      </main>

      <Footer />
      <EnquiryModal product={enquiryProduct} onClose={() => setEnquiryProduct(null)} />
    </div>
  );
}
