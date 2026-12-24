import { formatPrice } from "../lib/api";

export default function PriceHistoryChart({ history }) {
  const records = history?.records || [];
  if (!records.length) {
    return (
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
        No recorded price snapshots yet.
      </div>
    );
  }

  const prices = records.map((r) => Number(r.price));
  const minP = Math.min(...prices);
  const maxP = Math.max(...prices);
  const span = maxP - minP || 1;
  const width = 560;
  const height = 180;
  const padX = 24;
  const padY = 20;

  const points = records.map((r, idx) => {
    const x =
      records.length === 1
        ? width / 2
        : padX + (idx / (records.length - 1)) * (width - padX * 2);
    const y =
      records.length === 1
        ? height / 2
        : height - padY - ((Number(r.price) - minP) / span) * (height - padY * 2);
    return { x, y, ...r };
  });

  const polylinePoints = points.map((p) => `${p.x},${p.y}`).join(" ");

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl bg-violet-50 p-3 ring-1 ring-violet-100">
          <p className="text-xs text-slate-500">Current Price</p>
          <p className="mt-1 text-base font-extrabold text-brand">
            {formatPrice(history.current_price)}
          </p>
        </div>
        <div className="rounded-xl bg-emerald-50 p-3 ring-1 ring-emerald-100">
          <p className="text-xs text-slate-500">Lowest Recorded</p>
          <p className="mt-1 text-base font-extrabold text-emerald-700">
            {formatPrice(history.min_recorded_price)}
          </p>
        </div>
        <div className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200">
          <p className="text-xs text-slate-500">Highest Recorded</p>
          <p className="mt-1 text-base font-bold text-slate-800">
            {formatPrice(history.max_recorded_price)}
          </p>
        </div>
        <div className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200">
          <p className="text-xs text-slate-500">Previous Price</p>
          <p className="mt-1 text-base font-bold text-slate-800">
            {history.previous_price != null
              ? formatPrice(history.previous_price)
              : "Baseline"}
          </p>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white p-4">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-44 w-full"
          role="img"
          aria-label={`Price history chart for ${history.product_name || "product"}`}
        >
          <line x1={padX} y1={padY} x2={width - padX} y2={padY} stroke="#e2e8f0" strokeDasharray="4 4" />
          <line x1={padX} y1={height / 2} x2={width - padX} y2={height / 2} stroke="#e2e8f0" strokeDasharray="4 4" />
          <line x1={padX} y1={height - padY} x2={width - padX} y2={height - padY} stroke="#e2e8f0" />

          {points.length > 1 && (
            <polyline
              fill="none"
              stroke="#7C3AED"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
              points={polylinePoints}
            />
          )}

          {points.map((p, idx) => (
            <g key={idx}>
              <circle cx={p.x} cy={p.y} r="5" fill="#7C3AED" stroke="#ffffff" strokeWidth="2" />
              <title>
                {`${formatPrice(p.price)} (${p.merchant_name}) - ${new Date(p.recorded_at).toLocaleDateString("en-IN")}`}
              </title>
            </g>
          ))}
        </svg>

        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
          <span>{records.length} recorded price snapshot{records.length === 1 ? "" : "s"}</span>
          <span>
            Last updated:{" "}
            {history.last_updated
              ? new Date(history.last_updated).toLocaleString("en-IN", {
                  dateStyle: "medium",
                  timeStyle: "short",
                })
              : "-"}
          </span>
        </div>
      </div>
    </div>
  );
}
