import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Footer from "../components/Footer";
import Navbar from "../components/Navbar";
import PriceHistoryChart from "../components/PriceHistoryChart";
import { api, errorMessage } from "../lib/api";

export default function PriceHistoryPage() {
  const [products, setProducts] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [history, setHistory] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/products")
      .then((res) => {
        const list = res.data.products || [];
        setProducts(list);
        if (list.length > 0) setSelectedId(list[0].id);
        else setLoading(false);
      })
      .catch((err) => {
        setError(errorMessage(err, "Unable to load products."));
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    setLoading(true);
    api
      .get(`/ai/trends/${selectedId}`)
      .then((res) => {
        setHistory(res.data.history);
        setAnalysis(res.data.analysis);
      })
      .catch((err) => setError(errorMessage(err, "Unable to load price history.")))
      .finally(() => setLoading(false));
  }, [selectedId]);

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      <main className="mx-auto max-w-5xl px-5 py-12 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-brand">Verified Price Snapshots</p>
            <h1 className="mt-1 text-3xl font-bold text-slate-900">Price History Tracker</h1>
            <p className="mt-1 text-sm text-slate-500">
              Inspect recorded historical price snapshots — we never fabricate past prices.
            </p>
          </div>

          {products.length > 0 && (
            <select
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
              aria-label="Select product for price history"
              className="input max-w-xs"
            >
              {products.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          )}
        </div>

        {error && (
          <div className="card border border-red-200 bg-red-50 text-sm text-red-700">{error}</div>
        )}

        {loading ? (
          <div className="card p-10 text-center text-sm text-slate-500">Loading price history...</div>
        ) : history ? (
          <div className="card space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-xl font-bold text-slate-900">{history.product_name}</h2>
                {analysis && <p className="mt-1 text-sm text-slate-600">{analysis.recommendation}</p>}
              </div>
              <Link to={`/products/${selectedId}`} className="btn-primary text-xs">
                Open Product &amp; Set Alert
              </Link>
            </div>
            <PriceHistoryChart history={history} />
          </div>
        ) : null}
      </main>

      <Footer />
    </div>
  );
}
