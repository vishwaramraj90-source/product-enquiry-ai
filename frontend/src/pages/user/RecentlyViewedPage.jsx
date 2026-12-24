import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Footer from "../../components/Footer";
import Navbar from "../../components/Navbar";
import ProductCard from "../../components/ProductCard";
import { api, errorMessage } from "../../lib/api";

export default function RecentlyViewedPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/user/recently-viewed")
      .then((res) => setItems(res.data.items || []))
      .catch((err) => setError(errorMessage(err, "Unable to load recently viewed products.")))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-5 py-10 space-y-6">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Recently Viewed Products</h1>
          <p className="mt-1 text-sm text-slate-500">Jump back to products you recently explored.</p>
        </div>

        {error && <div className="card border border-red-200 bg-red-50 text-sm text-red-700">{error}</div>}

        {loading ? (
          <div className="card p-10 text-center text-sm text-slate-500">Loading history...</div>
        ) : items.length === 0 ? (
          <div className="card py-14 text-center">
            <h2 className="text-lg font-bold text-slate-800">No viewed products yet</h2>
            <Link to="/search" className="btn-primary mt-4">Explore Products</Link>
          </div>
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {items.map((p) => <ProductCard key={p.id} product={p} />)}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
