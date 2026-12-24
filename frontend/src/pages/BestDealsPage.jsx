import { useEffect, useState } from "react";
import EnquiryModal from "../components/EnquiryModal";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import ProductCard from "../components/ProductCard";
import { api, errorMessage } from "../lib/api";

export default function BestDealsPage() {
  const [deals, setDeals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [enquiryProduct, setEnquiryProduct] = useState(null);

  useEffect(() => {
    api
      .get("/deals", { params: { type: "best" } })
      .then((res) => setDeals(res.data.deals || []))
      .catch((err) => setError(errorMessage(err, "Unable to load best deals.")))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-5 py-12">
        <div className="mb-8">
          <p className="text-xs font-bold uppercase tracking-wider text-emerald-700">Lowest Verified Totals</p>
          <h1 className="mt-1 text-3xl font-bold text-slate-900">Best Deals Today</h1>
          <p className="mt-1 text-sm text-slate-500">
            Ranked by verified cross-platform savings and lowest total landed price.
          </p>
        </div>

        {loading ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((i) => <div key={i} className="card h-72 animate-pulse bg-slate-200/70" />)}
          </div>
        ) : error ? (
          <div className="card border border-red-200 bg-red-50 text-center text-sm text-red-700">{error}</div>
        ) : deals.length === 0 ? (
          <div className="card py-12 text-center text-sm text-slate-500">No deals available yet.</div>
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {deals.map((p) => (
              <ProductCard key={p.id} product={p} onEnquiry={setEnquiryProduct} />
            ))}
          </div>
        )}
      </main>
      <Footer />
      <EnquiryModal product={enquiryProduct} onClose={() => setEnquiryProduct(null)} />
    </div>
  );
}
