export default function Alert({ type = "error", message, onClose }) {
  if (!message) return null;
  const styles =
    type === "success"
      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
      : "border-red-200 bg-red-50 text-red-800";
  return (
    <div role={type === "error" ? "alert" : "status"} className={`flex items-start justify-between gap-3 rounded-lg border px-4 py-3 text-sm ${styles}`}>
      <span>{message}</span>
      {onClose && (
        <button type="button" onClick={onClose} className="font-semibold opacity-70 hover:opacity-100" aria-label="Dismiss message">
          ×
        </button>
      )}
    </div>
  );
}
