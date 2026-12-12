
import { useState } from "react";
import { api } from "../lib/api";

export default function AIAssistant() {
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! 👋 Welcome to Product Enquiry AI. I'm your shopping assistant. How can I help you today?"
    }
  ]);
  const [loading, setLoading] = useState(false);

  const sendMessage = async (e) => {
    e.preventDefault();

    const userMessage = message.trim();

    if (!userMessage || loading) return;

    setMessages((prev) => [
      ...prev,
      { role: "user", text: userMessage }
    ]);

    setMessage("");
    setLoading(true);

    try {
      const response = await api.post("/assistant/chat", {
        message: userMessage
      });

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: response.data.reply || "I couldn't generate a response."
        }
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text:
            error.response?.data?.error ||
            "Sorry! AI assistant is temporarily unavailable. Please try again."
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed bottom-6 right-6 z-50">

      {open && (
        <div className="mb-4 flex h-[480px] w-[350px] max-w-[calc(100vw-3rem)] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">

          <div className="flex items-center justify-between bg-slate-900 p-4 text-white">
            <div>
              <h3 className="font-semibold">🤖 AI Shopping Assistant</h3>
              <p className="text-xs text-slate-300">
                Powered by Gemini AI
              </p>
            </div>

            <button
              onClick={() => setOpen(false)}
              className="text-2xl"
              aria-label="Close assistant"
            >
              ×
            </button>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50 p-4">

            {messages.map((item, index) => (
              <div
                key={index}
                className={`max-w-[85%] whitespace-pre-wrap rounded-xl p-3 text-sm ${
                  item.role === "user"
                    ? "ml-auto bg-blue-600 text-white"
                    : "mr-auto bg-white text-slate-800 shadow-sm"
                }`}
              >
                {item.text}
              </div>
            ))}

            {loading && (
              <div className="mr-auto rounded-xl bg-white p-3 text-sm text-slate-500 shadow-sm">
                🤖 Thinking...
              </div>
            )}

          </div>

          <form
            onSubmit={sendMessage}
            className="flex gap-2 border-t border-slate-200 bg-white p-3"
          >
            <input
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Ask about a product..."
              maxLength={1000}
              disabled={loading}
              className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
            />

            <button
              type="submit"
              disabled={loading || !message.trim()}
              className="rounded-lg bg-blue-600 px-4 text-white hover:bg-blue-700 disabled:opacity-50"
            >
              Send
            </button>
          </form>

        </div>
      )}

      <button
        onClick={() => setOpen((prev) => !prev)}
        className="ml-auto flex h-16 w-16 items-center justify-center rounded-full bg-blue-600 text-3xl text-white shadow-xl transition hover:scale-105"
        aria-label="Toggle AI assistant"
      >
        🤖
      </button>

    </div>
  );
}
