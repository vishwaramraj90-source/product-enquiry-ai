import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PlatformLogo, { PLATFORM_LIST } from "../components/PlatformLogo";
import { api, errorMessage } from "../lib/api";

export default function CategoriesPage() {
  const [selectedPlatform, setSelectedPlatform] = useState("all");
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    setError("");
    api
      .get("/categories", {
        params: selectedPlatform !== "all" ? { platform: selectedPlatform } : {},
      })
      .then((res) => setCategories(res.data.categories || []))
      .catch((err) => setError(errorMessage(err, "Unable to load categories.")))
      .finally(() => setLoading(false));
  }, [selectedPlatform]);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-7xl px-5 py-12 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-brand">Browse by Category</p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">
              {selectedPlatform === "all"
                ? "All Platform Categories"
                : `${selectedPlatform.charAt(0).toUpperCase() + selectedPlatform.slice(1)} Categories`}
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              Categories populated dynamically from actual verified catalog availability.
            </p>
          </div>
          <Link to={`/platforms/${selectedPlatform}`} className="btn-secondary text-xs">
            Open Platform Store →
          </Link>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setSelectedPlatform("all")}
            className={`rounded-full px-4 py-1.5 text-xs font-bold transition ${
              selectedPlatform === "all"
                ? "bg-brand text-white shadow-sm"
                : "border border-slate-200 bg-white text-slate-700 hover:border-brand"
            }`}
          >
            All Platforms
          </button>
          {PLATFORM_LIST.map((plat) => (
            <button
              key={plat.slug}
              type="button"
              onClick={() => setSelectedPlatform(plat.slug)}
              className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-bold transition ${
                selectedPlatform === plat.slug
                  ? "border-brand bg-violet-50 text-brand ring-1 ring-brand/30"
                  : "border-slate-200 bg-white text-slate-700 hover:border-brand"
              }`}
            >
              <PlatformLogo slug={plat.slug} name={plat.name} size="xs" />
            </button>
          ))}
        </div>

        {loading ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((i) => (
              <div key={i} className="card h-32 animate-pulse bg-slate-200/70" />
            ))}
          </div>
        ) : error ? (
          <div className="card border border-red-200 bg-red-50 text-center text-sm text-red-700">
            {error}
          </div>
        ) : categories.length === 0 ? (
          <div className="card py-12 text-center text-sm text-slate-500">
            No categories available on this platform yet.
          </div>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {categories.map((cat) => (
              <Link
                key={cat.slug}
                to={`/platforms/${selectedPlatform}?category=${encodeURIComponent(cat.name)}`}
                className="card group flex items-center justify-between transition hover:-translate-y-0.5 hover:ring-brand/40 hover:shadow-soft"
              >
                <div>
                  <h2 className="text-lg font-bold text-slate-900 group-hover:text-brand">
                    {cat.name}
                  </h2>
                  <p className="mt-1 text-sm text-slate-500">
                    {cat.product_count} tracked product{cat.product_count === 1 ? "" : "s"}
                  </p>
                </div>
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-50 font-bold text-brand group-hover:bg-brand group-hover:text-white">
                  →
                </span>
              </Link>
            ))}
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}
