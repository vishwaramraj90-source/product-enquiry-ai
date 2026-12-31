import { useEffect, useRef, useState } from "react";
import { api, errorMessage, formatPrice } from "../lib/api";
import { formatUpdatedAt } from "../lib/offerMeta";
import PlatformLogo from "./PlatformLogo";
import ProductImage from "./ProductImage";

const QUICK_PROMPTS = [
  "Best deals under ₹2000",
  "Top rated headphones",
  "Lowest price today",
];

function inferSlug(name) {
  const clean = String(name || "").trim().toLowerCase();
  if (clean.includes("amazon")) return "amazon";
  if (clean.includes("flipkart")) return "flipkart";
  if (clean.includes("meesho")) return "meesho";
  if (clean.includes("myntra")) return "myntra";
  return "";
}

export default function Chatbot({ onSelectProduct, open: controlledOpen, onOpenChange }) {
  const [internalOpen, setInternalOpen] = useState(false);
  const isControlled = controlledOpen !== undefined;
  const isOpen = isControlled ? controlledOpen : internalOpen;

  const setIsOpen = (next) => {
    const value = typeof next === "function" ? next(isOpen) : next;
    if (!isControlled) setInternalOpen(value);
    if (onOpenChange) onOpenChange(value);
  };

  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! I'm your PricePilot AI shopping assistant. Ask me about products, prices, availability or recommendations!",
      products: [],
      mode: "",
    },
  ]);

  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading, isOpen]);

  async function submitPrompt(rawText) {
    const question = String(rawText ?? message).trim();
    if (!question || loading) return;

    setMessages((previous) => [
      ...previous,
      { role: "user", text: question },
    ]);

    if (rawText === undefined) setMessage("");
    setLoading(true);

    try {
      const response = await api.post("/assistant/chat", {
        message: question,
      });

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: response.data.reply || "I couldn't generate a response.",
          products: response.data.products || [],
          mode: response.data.mode || "",
        },
      ]);
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: errorMessage(
            error,
            "Sorry, something went wrong. Please try again."
          ),
          products: [],
          mode: "error",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function sendMessage(event) {
    event.preventDefault();
    submitPrompt();
  }

  function handleEnquiry(product) {
    if (onSelectProduct) {
      onSelectProduct(product);
      setIsOpen(false);
    }
  }

  return (
    <>
      {isOpen && (
        <div className="fixed bottom-24 right-4 z-40 flex h-[min(620px,calc(100vh-8rem))] w-[calc(100vw-2rem)] max-w-sm flex-col overflow-hidden rounded-2xl border border-violet-200/80 bg-white shadow-2xl sm:right-6">
          {/* Header */}
          <div className="flex items-center justify-between bg-gradient-to-r from-[#1b1040] via-[#3b1d84] to-brand px-5 py-4 text-white">
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/15 text-sm font-black ring-1 ring-white/25">
                PP
              </span>
              <div>
                <h3 className="font-bold leading-tight">PricePilot AI</h3>
                <p className="mt-0.5 text-[11px] text-violet-100">
                  <span className="mr-1.5 inline-block h-2 w-2 rounded-full bg-emerald-400" />
                  Powered by Gemini AI
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => setIsOpen(false)}
              className="rounded-lg px-2.5 py-1 text-xl leading-none hover:bg-white/15"
              aria-label="Close chatbot"
            >
              ×
            </button>
          </div>

          {/* Quick prompts */}
          <div className="flex gap-1.5 overflow-x-auto border-b border-slate-100 bg-white px-3 py-2">
            {QUICK_PROMPTS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                disabled={loading}
                onClick={() => submitPrompt(prompt)}
                className="shrink-0 rounded-full border border-violet-200 bg-violet-50/70 px-2.5 py-1 text-[11px] font-semibold text-brand transition hover:bg-violet-100 disabled:opacity-50"
              >
                {prompt}
              </button>
            ))}
          </div>

          {/* Chat messages */}
          <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50 p-4">
            {messages.map((item, index) => (
              <div key={index}>
                <div
                  className={`flex ${
                    item.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  <div
                    className={`max-w-[90%] whitespace-pre-wrap break-words rounded-2xl px-4 py-3 text-sm leading-6 ${
                      item.role === "user"
                        ? "rounded-br-sm bg-gradient-to-r from-brand to-indigo-600 text-white shadow-sm"
                        : "rounded-bl-sm border border-slate-200 bg-white text-slate-700 shadow-sm"
                    }`}
                  >
                    {item.role === "assistant" && item.mode && item.mode !== "error" && (
                      <div className="mb-1">
                        <span className={item.mode === "gemini" ? "badge-live" : "badge-demo"}>
                          {item.mode === "gemini" ? "Gemini AI" : "Offline AI Fallback"}
                        </span>
                      </div>
                    )}
                    {item.text}
                  </div>
                </div>

                {/* Recommended product cards */}
                {item.role === "assistant" &&
                  item.products?.length > 0 && (
                    <div className="mt-3 space-y-3">
                      {item.products.map((product) => {
                        const slug = product.best_merchant_slug || inferSlug(product.best_merchant);
                        const isDemo = Boolean(product.best_deal_is_demo);
                        const isUnavailable = Boolean(product.price_unavailable);
                        const updatedAt = formatUpdatedAt(product.best_deal_last_updated);
                        return (
                          <div
                            key={product.id}
                            className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"
                          >
                            <div className="flex h-36 items-center justify-center bg-slate-50 p-2">
                              <ProductImage
                                src={product.image_url}
                                alt={product.name}
                                className="h-full w-full object-contain"
                              />
                            </div>

                            <div className="p-3">
                              <div className="flex items-center justify-between gap-2">
                                <p className="text-[11px] font-bold uppercase text-brand">
                                  {product.category}
                                </p>
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                    product.availability === "In stock"
                                      ? "bg-emerald-50 text-emerald-700"
                                      : "bg-red-50 text-red-700"
                                  }`}
                                >
                                  {product.availability}
                                </span>
                              </div>

                              <h4 className="mt-1 font-bold text-slate-900">
                                {product.name}
                              </h4>

                              <p className="mt-1 line-clamp-2 text-xs text-slate-500">
                                {product.description}
                              </p>

                              {product.best_merchant && (
                                <div className="mt-2 flex items-center gap-1.5 rounded-lg bg-slate-50 px-2 py-1 text-[11px] text-slate-600">
                                  {slug && (
                                    <PlatformLogo
                                      slug={slug}
                                      name={product.best_merchant}
                                      size="xs"
                                      showName={false}
                                    />
                                  )}
                                  <span>{product.best_merchant}</span>
                                  <span className={`ml-auto ${isDemo || isUnavailable ? "badge-demo" : "badge-live"}`}>
                                    {isUnavailable ? "Price unavailable" : isDemo ? "Demo Estimate" : product.best_deal_label || "Verified"}
                                  </span>
                                </div>
                              )}
                              {updatedAt && (
                                <p className="mt-1 text-[10px] text-slate-400">Updated {updatedAt}</p>
                              )}

                              <div className="mt-2.5 flex items-center justify-between gap-2">
                                <span className={`font-extrabold ${isUnavailable ? "text-sm text-slate-500" : "text-lg text-slate-900"}`}>
                                  {isUnavailable ? "Price unavailable" : formatPrice(product.lowest_total_price || product.price)}
                                </span>
                                <a
                                  href={`/compare?ids=${product.id}`}
                                  className="text-xs font-bold text-brand hover:underline"
                                >
                                  Compare Prices
                                </a>
                              </div>

                              <button
                                type="button"
                                onClick={() => handleEnquiry(product)}
                                disabled={
                                  product.availability !== "In stock" ||
                                  !onSelectProduct
                                }
                                className="btn-primary mt-2.5 w-full py-2 text-xs"
                              >
                                {product.availability === "In stock"
                                  ? "Send Enquiry"
                                  : "Out of Stock"}
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
              </div>
            ))}

            {loading && (
              <div className="flex justify-start">
                <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-500 shadow-sm">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-brand" />
                  <span>Thinking...</span>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={sendMessage}
            className="flex gap-2 border-t border-slate-200 bg-white p-3"
          >
            <input
              type="text"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Ask about our products..."
              maxLength={1000}
              disabled={loading}
              className="input min-w-0 flex-1 py-2.5"
            />

            <button
              type="submit"
              disabled={loading || !message.trim()}
              className="btn-primary px-4 py-2.5 text-xs"
            >
              Send
            </button>
          </form>
        </div>
      )}

      {/* Floating chatbot button */}
      <button
        type="button"
        onClick={() => setIsOpen((previous) => !previous)}
        className="fixed bottom-5 right-5 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-br from-brand to-indigo-600 text-sm font-black text-white shadow-xl ring-4 ring-violet-200/60 transition hover:scale-105"
        aria-label={isOpen ? "Close chatbot" : "Open chatbot"}
        title="Chat with PricePilot AI"
      >
        {isOpen ? <span className="text-2xl leading-none">×</span> : "AI"}
      </button>
    </>
  );
}
