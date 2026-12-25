import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Footer from "../../components/Footer";
import Navbar from "../../components/Navbar";
import PlatformLogo from "../../components/PlatformLogo";
import ProductImage from "../../components/ProductImage";
import { api, errorMessage, formatPrice } from "../../lib/api";

export default function WishlistPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    api
      .get("/wishlist")
      .then((res) => setItems(res.data.items || []))
      .catch((err) => setError(errorMessage(err, "Unable to load wishlist.")))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function remove(productId) {
    try {
      await api.delete(`/wishlist/${productId}`);
      setItems((prev) => prev.filter((i) => i.product_id !== productId));
    } catch (err) {
      setError(errorMessage(err, "Could not remove item."));
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-6xl px-5 py-10 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-3xl font-bold text-slate-900">My Wishlist</h1>
            <p className="mt-1 text-sm text-slate-500">Saved products and their current lowest verified prices.</p>
          </div>
          <Link to="/search" className="btn-primary">Discover More</Link>
        </div>

        {error && <div className="card border border-red-200 bg-red-50 text-sm text-red-700">{error}</div>}

        {loading ? (
          <div className="card p-10 text-center text-sm text-slate-500">Loading wishlist...</div>
        ) : items.length === 0 ? (
          <div className="card py-14 text-center">
            <h2 className="text-lg font-bold text-slate-800">Your wishlist is empty</h2>
            <p className="mt-1 text-sm text-slate-500">Save products you want to monitor and compare.</p>
            <Link to="/search" className="btn-primary mt-4">Browse Products</Link>
          </div>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item) => (
              <article key={item.product_id} className="card flex flex-col gap-3">
                <Link to={`/products/${item.product_id}`} className="flex h-40 items-center justify-center rounded-xl bg-slate-50 p-3">
                  <ProductImage src={item.image_url} alt={item.name} />
                </Link>
                <div>
                  <p className="text-xs font-semibold uppercase text-brand">{item.category}</p>
                  <Link to={`/products/${item.product_id}`} className="mt-1 block font-bold text-slate-900 hover:text-brand">
                    {item.name}
                  </Link>
                  <p className="mt-2 text-lg font-extrabold text-slate-900">
                    {formatPrice(item.lowest_price || item.price)}
                  </p>
                  {item.best_merchant && (
                    <div className="mt-1 flex items-center gap-1.5">
                      <PlatformLogo slug={item.best_merchant_slug} name={item.best_merchant} size="xs" showName={false} />
                      <p className="text-xs text-emerald-700">Best on {item.best_merchant}</p>
                    </div>
                  )}
                </div>
                <div className="mt-auto flex gap-2 pt-2">
                  <Link to={`/products/${item.product_id}`} className="btn-primary flex-1 py-2 text-xs">
                    Compare &amp; Set Alert
                  </Link>
                  <button type="button" onClick={() => remove(item.product_id)} className="btn-secondary px-3 py-2 text-xs text-red-600">
                    Remove
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
