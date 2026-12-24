import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import { api, errorMessage } from "../lib/api";

export default function CategoriesPage() {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/categories")
      .then((res) => setCategories(res.data.categories || []))
      .catch((err) => setError(errorMessage(err, "Unable to load categories.")))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-7xl px-5 py-12">
        <div className="mb-8">
          <p className="text-xs font-bold uppercase tracking-wider text-brand">Browse by Category</p>
          <h1 className="mt-1 text-3xl font-bold text-slate-900">Product Categories</h1>
          <p className="mt-1 text-sm text-slate-500">
            Explore curated categories and compare prices across leading platforms.
          </p>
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
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {categories.map((cat) => (
              <Link
                key={cat.slug}
                to={`/search?category=${encodeURIComponent(cat.name)}`}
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
