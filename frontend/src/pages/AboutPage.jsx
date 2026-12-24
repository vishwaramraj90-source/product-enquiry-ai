import { Link } from "react-router-dom";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";

export default function AboutPage() {
  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-5xl px-5 py-12 space-y-10">
        <section className="card bg-gradient-to-br from-violet-50 via-white to-indigo-50 p-8">
          <span className="badge-brand">About PricePilot AI</span>
          <h1 className="mt-3 text-3xl font-extrabold text-slate-900 sm:text-4xl">
            Transparent Price Comparison &amp; AI Shopping Intelligence
          </h1>
          <p className="mt-4 text-sm leading-7 text-slate-600">
            PricePilot AI helps shoppers compare verified offers across Amazon, Flipkart, Meesho, and Myntra, track historical price snapshots, set target price drop alerts, and chat with a Gemini-powered shopping assistant grounded strictly in real database records.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link to="/search" className="btn-primary">Explore Catalogue</Link>
            <Link to="/assistant" className="btn-secondary">Try AI Assistant</Link>
          </div>
        </section>

        <section className="grid gap-6 md:grid-cols-3">
          <div className="card">
            <h2 className="font-bold text-slate-900">1. Official Adapter Architecture</h2>
            <p className="mt-2 text-sm text-slate-600">
              Each shopping platform runs through an isolated adapter supporting official partner APIs—never unauthorized scraping. Unconfigured platforms clearly display demo catalog estimates.
            </p>
          </div>
          <div className="card">
            <h2 className="font-bold text-slate-900">2. Honest Price History</h2>
            <p className="mt-2 text-sm text-slate-600">
              Every historical chart is backed by real timestamped snapshots in MongoDB Atlas. Minimum and previous prices reflect actual recorded observations.
            </p>
          </div>
          <div className="card">
            <h2 className="font-bold text-slate-900">3. Real-Time Alerts &amp; Enquiries</h2>
            <p className="mt-2 text-sm text-slate-600">
              Combine wishlist target price alerts with direct product enquiries, persistent in-app notifications, and reliable email delivery via Resend or SMTP.
            </p>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
