import { useEffect, useRef, useState } from "react";
import { api, errorMessage, formatPrice } from "../lib/api";
import ProductImage from "./ProductImage";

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
      text: "Hello! I'm your Product Enquiry AI assistant. Ask me about products, prices, availability or recommendations!",
      products: [],
    },
  ]);

  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading, isOpen]);

  async function sendMessage(event) {
    event.preventDefault();

    const question = message.trim();
    if (!question || loading) return;

    setMessages((previous) => [
      ...previous,
      { role: "user", text: question },
    ]);

    setMessage("");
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
        },
      ]);
    } finally {
      setLoading(false);
    }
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
        <div className="fixed bottom-24 right-4 z-40 flex h-[min(600px,calc(100vh-8rem))] w-[calc(100vw-2rem)] max-w-sm flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl sm:right-6">
          {/* Header */}
          <div className="flex items-center justify-between bg-navy px-5 py-4 text-white">
            <div>
              <h3 className="flex items-center gap-2 font-bold">
                <span aria-hidden="true">🤖</span>
                <span>Product Enquiry AI</span>
              </h3>
              <p className="mt-1 text-xs text-slate-300">
                <span className="mr-1 inline-block h-2 w-2 rounded-full bg-green-400" />
                Powered by Gemini AI
              </p>
            </div>

            <button
              type="button"
              onClick={() => setIsOpen(false)}
              className="rounded-lg px-3 py-1 text-xl hover:bg-white/10"
              aria-label="Close chatbot"
            >
              ×
            </button>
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
                        ? "rounded-br-sm bg-brand text-white"
                        : "rounded-bl-sm border border-slate-200 bg-white text-slate-700"
                    }`}
                  >
                    {item.text}
                  </div>
                </div>

                {/* Recommended product cards */}
                {item.role === "assistant" &&
                  item.products?.length > 0 && (
                    <div className="mt-3 space-y-3">
                      {item.products.map((product) => (
                        <div
                          key={product.id}
                          className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"
                        >
                          <div className="flex h-36 items-center justify-center bg-slate-100 p-2">
                            <ProductImage
                              src={product.image_url}
                              alt={product.name}
                              className="h-full w-full object-contain"
                            />
                          </div>

                          <div className="p-3">
                            <p className="text-xs font-semibold uppercase text-brand">
                              {product.category}
                            </p>

                            <h4 className="mt-1 font-bold text-slate-900">
                              {product.name}
                            </h4>

                            <p className="mt-1 line-clamp-2 text-sm text-slate-500">
                              {product.description}
                            </p>

                            <div className="mt-3 flex items-center justify-between gap-2">
                              <span className="text-lg font-extrabold text-slate-900">
                                {formatPrice(product.price)}
                              </span>

                              <span
                                className={`rounded-full px-2 py-1 text-xs font-semibold ${
                                  product.availability === "In stock"
                                    ? "bg-green-100 text-green-700"
                                    : "bg-red-100 text-red-700"
                                }`}
                              >
                                {product.availability}
                              </span>
                            </div>

                            <button
                              type="button"
                              onClick={() => handleEnquiry(product)}
                              disabled={
                                product.availability !== "In stock" ||
                                !onSelectProduct
                              }
                              className="mt-3 w-full rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                            >
                              {product.availability === "In stock"
                                ? "Send Enquiry"
                                : "Out of Stock"}
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
              </div>
            ))}

            {loading && (
              <div className="flex justify-start">
                <div className="flex items-center gap-2 rounded-xl border bg-white px-4 py-3 text-sm text-slate-500">
                  <span aria-hidden="true">🤖</span>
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
              className="min-w-0 flex-1 rounded-xl border border-slate-200 px-3 py-3 text-sm outline-none focus:border-brand"
            />

            <button
              type="submit"
              disabled={loading || !message.trim()}
              className="rounded-xl bg-brand px-4 text-sm font-semibold text-white disabled:opacity-50"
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
        className="fixed bottom-5 right-5 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-brand text-2xl text-white shadow-xl transition hover:scale-105"
        aria-label={isOpen ? "Close chatbot" : "Open chatbot"}
        title="Chat with AI"
      >
        {isOpen ? "×" : "🤖"}
      </button>
    </>
  );
}
