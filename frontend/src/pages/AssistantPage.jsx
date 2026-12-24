import { useState } from "react";
import { Link } from "react-router-dom";
import EnquiryModal from "../components/EnquiryModal";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import ProductImage from "../components/ProductImage";
import { api, errorMessage, formatPrice } from "../lib/api";

const SAMPLE_PROMPTS = [
  "Best headphones under ₹2000",
  "Suggest a good wireless mouse for office work",
  "Which products have the lowest price today?",
  "Compare audio products in our catalog",
];

export default function AssistantPage() {
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId] = useState(() => `pp-${Date.now()}`);
  const [enquiryProduct, setEnquiryProduct] = useState(null);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! I'm PricePilot AI, your intelligent shopping assistant. Ask me to compare products, find deals under a budget, or check availability!",
      products: [],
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
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: data.reply || "I couldn't generate a response.",
          products: data.products || [],
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: errorMessage(err, "AI assistant is temporarily unavailable."),
          products: [],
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
        <div>
          <span className="badge-brand">Powered by Gemini AI</span>
          <h1 className="mt-2 text-3xl font-bold text-slate-900">AI Shopping Assistant</h1>
          <p className="mt-1 text-sm text-slate-500">
            Grounded strictly in verified catalog records — never fabricates prices or specs.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => askAssistant(p)}
              disabled={loading}
              className="rounded-full border border-violet-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-brand transition hover:bg-violet-50"
            >
              {p}
            </button>
          ))}
        </div>

        <div className="card flex h-[540px] flex-col overflow-hidden p-0">
          <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50 p-5">
            {messages.map((item, idx) => (
              <div key={idx} className="space-y-3">
                <div className={`flex ${item.role === "user" ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6 ${
                      item.role === "user"
                        ? "bg-brand text-white"
                        : "border border-slate-200 bg-white text-slate-800 shadow-sm"
                    }`}
                  >
                    {item.text}
                  </div>
                </div>

                {item.role === "assistant" && item.products?.length > 0 && (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {item.products.map((prod) => (
                      <div key={prod.id} className="flex gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
                        <div className="h-20 w-20 shrink-0 overflow-hidden rounded-lg bg-slate-100 p-1">
                          <ProductImage src={prod.image_url} alt={prod.name} />
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-bold text-slate-900">{prod.name}</p>
                          <p className="text-sm font-extrabold text-brand">
                            {formatPrice(prod.lowest_total_price || prod.price)}
                          </p>
                          <div className="mt-2 flex gap-2">
                            <Link to={`/products/${prod.id}`} className="btn-secondary px-2.5 py-1 text-xs">
                              Compare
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
                    ))}
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="inline-block rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-500">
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
